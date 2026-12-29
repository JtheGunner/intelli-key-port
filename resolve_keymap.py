#!/usr/bin/env python3
"""
Resolve the *active* JetBrains keymap into a flat, fully-inherited XML - our own
replacement for the `intellij-keymap-xml-exporter` round-trip.

Why do this ourselves
---------------------
The external exporter mangles keystrokes it cannot represent (it turned
`ctrl §`, stored by the IDE as `ctrl #10000a7`, into `ctrl UNKNOWN`). Reading
the IDE's own keymap files and walking the `parent=` chain keeps every token
intact and removes the third-party dependency.

What it does
------------
1. Locate the IDE install (via its `product-info.json`) and the matching
   config dir (`product-info.json` -> `dataDirectoryName`).  macOS, Windows
   and Linux, standalone installs and JetBrains Toolbox.
2. Read the ACTIVE keymap name from
   `<config>/options/mac/keymap.xml` (macOS) or `<config>/options/keymap.xml`
   -> `<active_keymap name="..."/>`.  `--keymap` overrides this.
3. Walk parent -> child (`$default` -> ... -> active), merging:
     * child <action id> with >=1 shortcut  -> REPLACES the parent's list
     * child <action id/> with no shortcut  -> clears the parent's list
   plus the shortcuts plugins register in their `META-INF/*.xml`
   (`<keyboard-shortcut keymap="$default"/>`), which live outside keymaps/*.xml.
4. Write `source/<name>.resolved.xml` (picked up by generate.py, which prefers
   *.resolved.xml when present).

Usage
-----
    python3 resolve_keymap.py                       # active keymap of the newest PhpStorm
    python3 resolve_keymap.py --product IntelliJIdea
    python3 resolve_keymap.py --keymap "macOS"      # a specific keymap (built-in or user)
    python3 resolve_keymap.py --app "/path/to/IDE"  # explicit install
    python3 resolve_keymap.py --config-dir "/path/to/<Product><version>"
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr

import ui

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "source"
IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"

# Path of the *.resolved.xml written by the latest main() call (read by port.py).
last_output: Path | None = None

# `--product` value -> substrings that identify the install (product-info.json
# "name") and the config-dir prefix (dataDirectoryName / folder name).
PRODUCTS = {
    "PhpStorm": ("PhpStorm",),
    "IntelliJIdea": ("IntelliJ IDEA", "IdeaIC", "IdeaIU"),
    "WebStorm": ("WebStorm",),
    "PyCharm": ("PyCharm",),
    "DataGrip": ("DataGrip",),
    "GoLand": ("GoLand",),
    "RubyMine": ("RubyMine",),
    "CLion": ("CLion",),
    "Rider": ("Rider",),
    "RustRover": ("RustRover",),
    "AndroidStudio": ("Android Studio",),
}

# Config-dir name prefixes (<Prefix><version>) of every known IDE, matched
# case-insensitively when listing install targets.
CONFIG_DIR_PREFIXES = (
    "PhpStorm", "IntelliJIdea", "IdeaIC", "WebStorm", "PyCharm", "DataGrip",
    "GoLand", "RubyMine", "CLion", "Rider", "RustRover", "AndroidStudio",
    "PyCharmCE", "AndroidStudioPreview", "DataSpell", "Aqua",
)


# --------------------------------------------------------------------------- #
# platform-aware locations
# --------------------------------------------------------------------------- #
def jetbrains_config_homes() -> list[Path]:
    """Every place a JetBrains IDE keeps its <Product><version> config dir."""
    home = Path.home()
    out: list[Path] = []
    # Android Studio keeps its config under the vendor folder "Google".
    if IS_MAC:
        base = home / "Library" / "Application Support"
        out += [base / "JetBrains", base / "Google"]
    elif IS_WIN:
        base = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
        out += [base / "JetBrains", base / "Google"]
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config"))
        out += [base / "JetBrains", base / "Google"]
        # Flatpak IDEs write config into their sandbox, not ~/.config
        for var in sorted(Path(home / ".var" / "app").glob("*")):
            out += [var / "config" / "JetBrains", var / "data" / "JetBrains"]
    return [d for d in out if d.is_dir()]


def install_search_roots() -> list[Path]:
    home = Path.home()
    roots: list[Path] = []
    if IS_MAC:
        roots += [Path("/Applications"), home / "Applications",
                  home / "Library" / "Application Support" / "JetBrains" / "Toolbox" / "apps"]
    elif IS_WIN:
        for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
            if os.environ.get(env):
                roots.append(Path(os.environ[env]) / "JetBrains")
        if os.environ.get("LOCALAPPDATA"):
            la = Path(os.environ["LOCALAPPDATA"])
            roots += [la / "Programs", la / "JetBrains" / "Toolbox" / "apps", la / "JetBrains"]
    else:
        roots += [
            Path("/opt"), Path("/usr/local"), Path("/usr/local/share/JetBrains"),
            Path("/snap"),
            home / "Applications",
            home / ".local" / "share" / "JetBrains",
            home / ".local" / "share" / "JetBrains" / "Toolbox" / "apps",
            home / ".local" / "share" / "applications",
            Path("/opt/android-studio"), home / "android-studio",
            # Flatpak install trees (system + per-user)
            Path("/var/lib/flatpak/app"),
            home / ".local" / "share" / "flatpak" / "app",
        ]
    return [r for r in roots if r.exists()]


def _product_info_dirs(root: Path, max_depth: int = 7):
    """Yield every product-info.json at most `max_depth` levels below `root`.

    macOS: only .app bundles carry it (fast targeted glob). Elsewhere a
    depth-limited os.walk covers every layout in one pass - plain tar.gz
    (<dir>/), JetBrains Toolbox (<app>/ch-0/<build>/), Snap (<snap>/current/),
    Flatpak (<id>/current/active/files/[extra/...]/).
    """
    if IS_MAC:
        for pat in ("*.app/Contents/Resources/product-info.json",
                    "*/*.app/Contents/Resources/product-info.json",
                    "*/*/*.app/Contents/Resources/product-info.json"):
            yield from root.glob(pat)
        return
    root = root.resolve()
    base_depth = len(root.parts)
    skip = {".git", "jbr", "jre", "bin", "help", "license", "redist", "lib"}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
        if "product-info.json" in filenames:
            yield Path(dirpath) / "product-info.json"
        if len(Path(dirpath).parts) - base_depth >= max_depth:
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if d not in skip]


# Pre-2025.3 IDEs ship one lib/app.jar. 2025.3+/2026.x split the platform into
# many lib/*.jar module jars and drop app.jar entirely (built-in keymaps moved
# to lib/intellij.platform.ide.impl.jar). Accept both layouts, and stay lenient
# for future repackagings - product-info.json already proved this is the IDE.
CORE_JARS = ("app.jar", "intellij.platform.ide.impl.jar")


def is_ide_lib(lib_dir: Path) -> bool:
    """True if `lib_dir` looks like a JetBrains IDE's lib/ directory."""
    if not lib_dir.is_dir():
        return False
    if any((lib_dir / n).is_file() for n in CORE_JARS):
        return True
    return any(lib_dir.glob("*.jar"))


def discover_installs(product: str):
    """Return [(version_tuple, install_dir, lib_dir, plugins_dir, data_dir_name), ...]."""
    names = PRODUCTS.get(product, (product,))
    found = {}
    for root in install_search_roots():
        for info_path in _product_info_dirs(root):
            try:
                info = json.loads(info_path.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                continue
            if not any(n.lower() in info.get("name", "").lower() for n in names):
                continue
            # macOS: info is at <app>/Contents/Resources/ ; home = <app>/Contents
            # win/linux: info is at <install>/ ; home = <install>
            if info_path.parent.name == "Resources" and info_path.parent.parent.name == "Contents":
                home = info_path.parent.parent
                install_dir = home.parent
            else:
                home = info_path.parent
                install_dir = home
            lib = home / "lib"
            if not is_ide_lib(lib):
                continue
            ver = tuple(int(x) for x in re.findall(r"\d+", info.get("version", "0"))[:4]) or (0,)
            found[install_dir] = (ver, install_dir, lib, home / "plugins",
                                  info.get("dataDirectoryName", ""))
    return sorted(found.values())


def resolve_install(product: str, app_override: str | None):
    if app_override:
        hint = Path(app_override).expanduser()
        if not hint.exists():
            raise SystemExit(f"--app not found: {hint}")
        for base in (hint, hint / "Contents", *sorted(hint.glob("*/Contents")),
                     *sorted(hint.glob("*")), *sorted(hint.glob("*/*"))):
            if is_ide_lib(base / "lib"):
                data = ""
                for name in ("Resources/product-info.json", "product-info.json",
                             "../product-info.json"):
                    p = base / name
                    if p.is_file():
                        try:
                            data = json.loads(p.read_text(encoding="utf-8")).get("dataDirectoryName", "")
                        except ValueError:
                            pass
                        break
                return base / "lib", base / "plugins", data
        raise SystemExit(f"no IDE lib/ directory found under {hint}")
    installs = discover_installs(product)
    if not installs:
        raise SystemExit(
            f"no {product} install found. Searched: "
            + ", ".join(str(r) for r in install_search_roots())
            + "  - pass --app /path/to/IDE"
        )
    if len(installs) > 1:
        others = ", ".join(".".join(map(str, v)) for v, *_ in installs[:-1])
        ui.note(f"{len(installs)} {product} installs; using newest "
                f"{'.'.join(map(str, installs[-1][0]))} (others: {others})")
    _, _, lib, plugins, data = installs[-1]
    return lib, plugins, data


def resolve_config_dir(product: str, config_override: str | None, data_dir_name: str) -> Path:
    if config_override:
        p = Path(config_override).expanduser()
        if not (p / "options").is_dir() and not (p / "keymaps").is_dir():
            raise SystemExit(f"--config-dir has no options/ or keymaps/: {p}")
        return p
    homes = jetbrains_config_homes()
    # exact match via product-info.json -> dataDirectoryName
    if data_dir_name:
        for home in homes:
            if (home / data_dir_name).is_dir():
                return home / data_dir_name
    # fall back: newest <product>* dir (with options/ or keymaps/) across all homes
    cands = sorted(
        (d for home in homes for d in home.glob(f"{product}*")
         if (d / "options").is_dir() or (d / "keymaps").is_dir()),
        key=lambda d: d.stat().st_mtime,
    )
    if not cands:
        raise SystemExit(
            f"no {product} config dir found under: "
            + ", ".join(str(h) for h in homes)
        )
    return cands[-1]


def read_active_keymap(config_dir: Path) -> str | None:
    """`<active_keymap name>` from options/mac/keymap.xml (mac) or options/keymap.xml."""
    order = ["options/mac/keymap.xml", "options/keymap.xml"] if IS_MAC \
        else ["options/keymap.xml", "options/mac/keymap.xml"]
    for rel in order:
        p = config_dir / rel
        if not p.is_file():
            continue
        try:
            root = ET.fromstring(p.read_text(encoding="utf-8"))
        except ET.ParseError:
            continue
        el = root.find(".//active_keymap")
        if el is not None and el.get("name"):
            return el.get("name")
    return None


# --------------------------------------------------------------------------- #
# keymap sources + resolution
# --------------------------------------------------------------------------- #
def _has_keymap_entries(jar: Path) -> bool:
    """True if `jar` is a readable zip containing `keymaps/*.xml` entries."""
    if not jar.is_file():
        return False
    try:
        with zipfile.ZipFile(jar) as z:
            return any(re.fullmatch(r"keymaps/.+\.xml", n) for n in z.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


class KeymapSource:
    """Keymap XML text by name, from the config dir or the IDE's jars."""

    def __init__(self, config_keymaps: Path, lib_dir: Path, plugins_dir: Path):
        self.config_keymaps = config_keymaps
        # Built-in keymaps: lib/app.jar (pre-2025.3) or, since the platform
        # split, lib/intellij.platform.ide.impl.jar. Fall back to scanning
        # every lib jar for a keymaps/ entry if neither is where we expect.
        # The core jar can exist without holding keymaps/ (2026.3 moved them to
        # intellij.platform.resources.jar), so only trust it if it has some.
        jars = [lib_dir / n for n in CORE_JARS
                if _has_keymap_entries(lib_dir / n)]
        if not jars and lib_dir.is_dir():
            for jar in sorted(lib_dir.glob("*.jar")):
                if _has_keymap_entries(jar):
                    jars.append(jar)
                    break
        if plugins_dir.is_dir():
            jars += sorted(plugins_dir.glob("keymap-*/lib/*.jar"))
        # user keymaps: indexed by file stem AND by the <keymap name=""> inside,
        # because the file name need not equal the display name.
        self._user_index: dict[str, Path] = {}
        self._user_names: list[str] = []
        for f in sorted(config_keymaps.glob("*.xml")) if config_keymaps.is_dir() else []:
            try:
                inner = ET.fromstring(f.read_text(encoding="utf-8")).get("name")
            except (ET.ParseError, OSError, UnicodeDecodeError):
                inner = None
            self._user_index.setdefault(f.stem, f)
            if inner:
                self._user_index.setdefault(inner, f)
            self._user_names.append(inner or f.stem)
        # index built-in keymaps by BOTH the file stem and the <keymap name="">
        # attribute inside (newer IDEs show "macOS" but ship "Mac OS X 10.5+.xml").
        self._jar_index: dict[str, tuple[Path, str]] = {}
        for jar in jars:
            if not jar.is_file():
                continue
            with zipfile.ZipFile(jar) as z:
                for n in z.namelist():
                    m = re.fullmatch(r"keymaps/(.+)\.xml", n)
                    if not m:
                        continue
                    self._jar_index.setdefault(m.group(1), (jar, n))
                    try:
                        inner = ET.fromstring(z.read(n)).get("name")
                    except ET.ParseError:
                        inner = None
                    if inner:
                        self._jar_index.setdefault(inner, (jar, n))

    # display-name -> shipped keymap name (the IDE UI renames some built-ins)
    ALIASES = {
        "macos": "Mac OS X 10.5+", "macos 10.5+": "Mac OS X 10.5+",
        "mac os x 10.5+": "Mac OS X 10.5+", "os x 10.5+": "Mac OS X 10.5+",
        "gnome": "Default for GNOME", "kde": "Default for KDE",
        "xwin": "Default for XWin", "default for gnome/kde": "Default for XWin",
        "windows": "$default", "default": "$default",
    }

    def _user_file(self, name: str) -> Path | None:
        if name in self._user_index:
            return self._user_index[name]
        stem = self.config_keymaps / f"{name}.xml"
        return stem if stem.is_file() else None

    def canonical(self, name: str) -> str:
        if self._user_file(name) or name in self._jar_index:
            return name
        return self.ALIASES.get(name.strip().lower(), name)

    def has(self, name: str) -> bool:
        name = self.canonical(name)
        return self._user_file(name) is not None or name in self._jar_index

    def get(self, name: str) -> str:
        name = self.canonical(name)
        local = self._user_file(name)
        if local is not None:
            return local.read_text(encoding="utf-8")
        if name in self._jar_index:
            jar, entry = self._jar_index[name]
            with zipfile.ZipFile(jar) as z:
                return z.read(entry).decode("utf-8")
        raise SystemExit(
            f"keymap '{name}' not found (referenced as a parent or via --keymap).\n"
            f"  user keymaps : {', '.join(self.user_keymaps()) or '(none)'}\n"
            f"  built-in     : {', '.join(self.builtin_keymaps())}\n"
            "  If this is a plugin keymap (e.g. a ReSharper/VS keymap in Rider), make sure\n"
            "  that plugin is installed in the IDE, or pass --keymap with a resolvable name."
        )

    def user_keymaps(self) -> list[str]:
        return sorted(self._user_names)

    def builtin_keymaps(self) -> list[str]:
        return sorted(self._jar_index)


def parse_actions(xml_text: str):
    root = ET.fromstring(xml_text)
    out: dict[str, dict] = {}
    for a in root.findall("action"):
        aid = a.get("id")
        kbd = [(ks.get("first-keystroke"), ks.get("second-keystroke"))
               for ks in a.findall("keyboard-shortcut")]
        mouse = [ms.get("keystroke") for ms in a.findall("mouse-shortcut")]
        out[aid] = {"kbd": kbd, "mouse": mouse, "empty": not kbd and not mouse}
    return root.get("parent"), out


def plugin_default_shortcuts(plugins_dir: Path, lib_dir: Path, keymap_names: set[str]):
    """Shortcuts plugins register in META-INF/*.xml for a keymap (real IDE
    defaults that live outside keymaps/*.xml).

    -> {keymap_name: {action_id: {"add": [...], "remove": [...]}}}
    """
    acc: dict[str, dict[str, dict]] = {n: {} for n in keymap_names}
    jars = []
    if plugins_dir.is_dir():
        jars += sorted(plugins_dir.glob("**/*.jar"))
    jars += sorted(lib_dir.glob("**/*.jar"))   # incl. lib/modules/*.jar (VCS etc.)
    for jar in jars:
        try:
            zf = zipfile.ZipFile(jar)
        except (zipfile.BadZipFile, OSError):
            continue
        with zf:
            for entry in zf.namelist():
                if not (entry.startswith("META-INF/") and entry.endswith(".xml")):
                    continue
                try:
                    root = ET.fromstring(zf.read(entry))
                except ET.ParseError:
                    continue
                for node in root.iter():
                    if node.tag not in ("action", "reference"):
                        continue
                    aid = node.get("id") or node.get("ref")
                    if not aid:
                        continue
                    for ks in node.findall("keyboard-shortcut"):
                        if ks.get("keymap") not in keymap_names:
                            continue
                        combo = (ks.get("first-keystroke"), ks.get("second-keystroke"))
                        if not combo[0]:
                            continue
                        slot = acc[ks.get("keymap")].setdefault(aid, {"add": [], "remove": []})
                        bucket = "remove" if ks.get("remove") == "true" else "add"
                        if combo not in slot[bucket]:
                            slot[bucket].append(combo)
    return acc


def resolve(name: str, src: KeymapSource, plugins_dir: Path, lib_dir: Path):
    chain: list[str] = []
    layers: list[dict] = []
    cur, seen = name, set()
    while cur:
        if cur in seen:
            raise SystemExit(f"cycle in keymap parents at '{cur}'")
        seen.add(cur)
        parent, actions = parse_actions(src.get(cur))
        chain.append(cur)
        layers.append(actions)
        cur = parent
    chain.reverse()
    layers.reverse()  # root ($default) first

    plugin = plugin_default_shortcuts(plugins_dir, lib_dir, set(chain))
    plugin_added = 0
    merged: dict[str, dict] = {}
    for layer_name, actions in zip(chain, layers):
        for aid, slot in plugin.get(layer_name, {}).items():
            cur_kbd = merged.get(aid, {}).get("kbd", []) if aid in merged else []
            cur_kbd = [c for c in cur_kbd if c not in slot["remove"]]
            for c in slot["add"]:
                if c not in cur_kbd:
                    cur_kbd.append(c)
                    plugin_added += 1
            merged.setdefault(aid, {"kbd": [], "mouse": []})["kbd"] = cur_kbd
        for aid, spec in actions.items():
            if spec["empty"]:
                merged[aid] = {"kbd": [], "mouse": []}
            else:
                merged[aid] = {"kbd": list(spec["kbd"]), "mouse": list(spec["mouse"])}
    return chain, merged, plugin_added


def write_resolved(name: str, chain: list[str], merged: dict[str, dict]):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-") or "keymap"
    lines = [
        "<!-- GENERATED by resolve_keymap.py - flattened from the IDE's own keymap files. -->",
        f"<!-- inheritance chain: {' -> '.join(chain)} -->",
        f"<keymap version=\"1\" name={quoteattr(name)}>",
    ]
    kept = 0
    for aid in sorted(merged):
        spec = merged[aid]
        if not spec["kbd"] and not spec["mouse"]:
            continue
        kept += 1
        lines.append(f"  <action id={quoteattr(aid)}>")
        for first, second in spec["kbd"]:
            attrs = f" first-keystroke={quoteattr(first)}"
            if second:
                attrs += f" second-keystroke={quoteattr(second)}"
            lines.append(f"    <keyboard-shortcut{attrs} />")
        for ms in spec["mouse"]:
            lines.append(f"    <mouse-shortcut keystroke={quoteattr(ms)} />")
        lines.append("  </action>")
    lines.append("</keymap>")
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"{safe}.resolved.xml"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, kept


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--product", default="PhpStorm",
                    help=f"JetBrains product (default: PhpStorm). Known: {', '.join(PRODUCTS)}")
    ap.add_argument("--keymap", help="keymap name to resolve (default: the IDE's active keymap)")
    ap.add_argument("--config-dir", help="explicit <Product><version> config dir")
    ap.add_argument("--app", help="explicit IDE install dir / .app bundle")
    ui.add_no_color_argument(ap)
    return ap


def main(argv: list[str] | None = None) -> int:
    global last_output
    args = build_arg_parser().parse_args(argv)
    ui.configure(no_color=args.no_color)
    ui.heading("Resolve")

    lib_dir, plugins_dir, data_dir_name = resolve_install(args.product, args.app)
    config_dir = resolve_config_dir(args.product, args.config_dir, data_dir_name)
    src = KeymapSource(config_dir / "keymaps", lib_dir, plugins_dir)

    if args.keymap:
        name, how = args.keymap, "--keymap"
    else:
        name = read_active_keymap(config_dir)
        how = "active keymap"
        if not name:
            users = src.user_keymaps()
            if len(users) == 1:
                name, how = users[0], "only user keymap (active unknown)"
            else:
                raise SystemExit(
                    "could not read the active keymap from "
                    f"{config_dir/'options'} and there "
                    + (f"are {len(users)} user keymaps ({', '.join(users)})"
                       if users else "are no user keymaps")
                    + " - pass --keymap <name> (built-in names work too, e.g. \"macOS\")"
                )

    if not src.has(name):
        raise SystemExit(
            f"keymap '{name}' not found.\n"
            f"  user keymaps : {', '.join(src.user_keymaps()) or '(none)'}\n"
            f"  built-in     : {', '.join(src.builtin_keymaps())}"
        )
    name = src.canonical(name)

    chain, merged, plugin_added = resolve(name, src, plugins_dir, lib_dir)
    out, kept = write_resolved(name, chain, merged)
    last_output = out

    install_root = lib_dir.parent.parent if lib_dir.parent.name == "Contents" else lib_dir.parent
    rows: list[tuple[str, object]] = [
        ("product", args.product),
        ("config", config_dir),
        ("install", install_root),
        ("keymap", f"{name}   ({how})"),
        ("chain", " -> ".join(chain)),
        ("actions", f"{kept} with shortcuts (incl. {plugin_added} from plugin descriptors)"),
        ("output", out.relative_to(ROOT)),
    ]
    ext = sorted({t for spec in merged.values() for f, s in spec["kbd"]
                  for t in re.findall(r"#[0-9a-fA-F]+", f or "")})
    if ext:
        rows.append(("extended", ", ".join(
            f"{t} = {chr(int(t[1:], 16) & 0xFFFF)!r}" for t in ext)))
    ui.fields(rows)
    return 0


if __name__ == "__main__":
    ui.run_cli(main)
