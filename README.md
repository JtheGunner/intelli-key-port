<div align="center">

# ⌨️ IntelliKeyPort

**One keymap to rule them all.**
Carry the keybindings you actually care about from *any* JetBrains / IntelliJ IDE
into the rest of your editors.

<code>🧠 JetBrains · Android Studio</code> &nbsp;→&nbsp; <code>🔄 IntelliKeyPort</code> &nbsp;→&nbsp; <code>💻 VS Code · Cursor · Windsurf · Antigravity · JetBrains · Android Studio</code>

![License](https://img.shields.io/badge/license-MIT-22c55e?style=flat-square)
![Python](https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-none-8b5cf6?style=flat-square)
![Platforms](https://img.shields.io/badge/macOS%20·%20Windows%20·%20Linux-supported-0ea5e9?style=flat-square)
![PRs welcome](https://img.shields.io/badge/PRs-welcome-f59e0b?style=flat-square)

</div>

---

## 🎯 What it is

Pick a keymap in one IntelliJ-based IDE — IntelliJ IDEA, PhpStorm, WebStorm,
PyCharm, GoLand, DataGrip, Rider, … or Android Studio — and IntelliKeyPort reproduces it in the **VS Code family**
(VS Code, VS Code Insiders, VSCodium, Cursor, Windsurf, Antigravity) and in **other JetBrains IDEs and Android Studio**.

It does the whole trip from A to Z:

|    | Step        | Description                                                                                                                             |
|:--:|-------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| 📤 | **Export**  | reads the keymap that is *currently active* in your IntelliJ IDE, straight from the IDE's own config files — no third-party export step |
| 🔀 | **Convert** | rewrites it as a VS Code `keybindings.json`, mapping IntelliJ action ids → VS Code commands and AWT keystrokes → VS Code keys           |
| 📥 | **Import**  | drops it into the editor(s) you choose, backing up whatever was there first                                                             |

Every path is derived at runtime from the OS and the IDE's `product-info.json`,
so nothing is tied to one machine or user. **Re-run it whenever your JetBrains
keymap changes** and every editor stays in sync — the shortcuts that matter are
identical everywhere.

### ✨ At a glance

|                                  |                                                                                    |
|----------------------------------|------------------------------------------------------------------------------------|
| 📥&nbsp;&nbsp;**Input**          | the active keymap of any JetBrains IDE or Android Studio (or a hand-exported `.xml`) |
| 📤&nbsp;&nbsp;**Output**         | a `keybindings.json` for VS Code-family editors; a new `<name> (ported)` keymap for JetBrains IDEs and Android Studio |
| 🧰&nbsp;&nbsp;**Dependencies**   | none — Python 3 standard library only                                              |
| 💾&nbsp;&nbsp;**Safe**           | every file it overwrites is backed up as `…bak-<timestamp>`; your original JetBrains keymaps are never touched |
| 🔁&nbsp;&nbsp;**Repeatable**     | idempotent; discovery happens at runtime, so it survives IDE updates               |
| 🖥️&nbsp;&nbsp;**Cross-platform** | macOS, Windows, Linux (incl. JetBrains Toolbox, Snap, Flatpak)                     |

---

## 🧭 Workflow

```text
  ┌────────────────────────────────────────────────────────────┐
  │  1.  Pick the right keymap in your IntelliJ IDE             │  Settings → Keymap
  │  2.  Run the tool                          ./port.py        │
  │  3.  Tick the editors to import into       [x] Code  [x] …  │  checkbox prompt
  │  4.  Done — reload each editor window                       │
  └────────────────────────────────────────────────────────────┘
```

`./port.py` with no arguments resolves the active keymap, regenerates
`keybindings.generated.json`, and — when more than one editor is installed, and
you are on a terminal — shows an arrow-key checkbox list so you tick the
targets.

---

## 🚀 Quick start

```sh
git clone https://github.com/JtheGunner/intelli-key-port.git intelli-key-port
cd intelli-key-port

# macOS / Linux
./port.py

# Ctrl-based keymap (Windows / XWin style) on a Mac? add the matching layer
./port.py --layer windows-keymap

#  Windows
python port.py
```

> [!TIP]
> **No JetBrains IDE on this machine?** – Then you've two options
>> 1. Export the keymap by hand (*Settings → Keymap → gear ⚙️ → Export Keymap*), drop the `.xml` into source/`
>> 2. use the bundled `source/default.xml` — the stock IntelliJ `$default` keymap
>
> run `./port.py --skip-resolve`. That path is pure Python and needs no IDE detection.

---

## 🧩 How it fits together

IntelliKeyPort is a small set of plain-Python scripts plus **one**
hand-maintained data file. `port.py` runs a three-stage pipeline — read it
top to bottom:

```yaml
   "IntelliJ IDE · your active keymap"
     │
   ▼   resolve_keymap.py: find the IDE, flatten the parent chain
     "source/<name>.resolved.xml"
     │
   ▼   generate.py: actions → commands, keys → keys
     "keybindings.generated.json + report.md"
     │
   ▼   install.py: timestamped backup, then write
     "VS Code · Cursor · Windsurf · Antigravity · …"
```

Each stage is also a standalone script; `port.py` just runs the three in order
and stops at the first failure.

### 📂 The files

| File                              | Role                                                                                                                                                                                                                                                                                                                                     |
|-----------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 🎬&nbsp;&nbsp;`port.py`           | One-shot driver: `resolve → generate → install`. A failing stage stops the chain.                                                                                                                                                                                                                                                        |
| 🔍&nbsp;&nbsp;`resolve_keymap.py` | **Stage 1.** Locates the JetBrains IDE (`/Applications`, Program Files, `/opt`, JetBrains Toolbox, Snap, Flatpak), finds its config directory, reads `keymap.xml` for the active keymap, walks the parent chain (`$default → … → your keymap`), and folds in plugin-registered defaults (Git, etc.). → one flat `source/*.resolved.xml`. |
| 🏗️&nbsp;&nbsp;`generate.py`       | **Stage 2.** Turns the resolved keymap into a VS Code `keybindings.json` *delta*: applies the `k--kato` mapping tables + the curated layers, decodes extended key codes, adds `when` guards (terminal keys, suggest popup), and detects/resolves key collisions. → `keybindings.generated.json` + a readable `report.md`.                                     |
| 📦&nbsp;&nbsp;`install.py`        | **Stage 3.** Detects installed VS Code-family editors and JetBrains IDEs (incl. Android Studio). VS Code-family: backs up `keybindings.json` as `…bak-<timestamp>`, then writes the generated file. JetBrains: writes the resolved keymap as a new `<name> (ported)` keymap into the IDE's `keymaps/` folder. Interactive checkbox picker; JetBrains IDEs are opt-in (picker or `--only`).                                                                                                                         |
| 🎛️&nbsp;&nbsp;`overrides.jsonc`   | **Base layer**, always applied: keymap- and machine-neutral fixes that steer stage 2 — see below.                                                                                                                                                                                                                                        |
| 🧅&nbsp;&nbsp;`layers/`           | **Optional layers**, stacked on the base only with `--layer NAME` — see below.                                                                                                                                                                                                                                                           |
| 🧷&nbsp;&nbsp;`kkato.py`          | Locates the `k--kato` extension's resources (newest installed copy, else `vendor/kkato/`).                                                                                                                                                                                                                                               |
| ☑️&nbsp;&nbsp;`prompt_select.py`  | Stdlib arrow-key checkbox prompt used by `install.py`.                                                                                                                                                                                                                                                                                   |
| 🔄&nbsp;&nbsp;`sync_vendor.py`    | Refreshes `vendor/kkato/` from the installed extension.                                                                                                                                                                                                                                                                                  |
| 🗃️&nbsp;&nbsp;`vendor/kkato/`     | Pinned copy of the `k--kato` mapping tables + a `VERSION` file — offline fallback for a fresh checkout / CI. Don't edit it by hand: `sync_vendor.py` overwrites it.                                                                                                                                                                                                                             |
| 🎨&nbsp;&nbsp;`ui.py`             | Shared terminal output of all scripts: headings, aligned values, message prefixes, and the decision whether to use colours. |
| 🧬&nbsp;&nbsp;`jb_keymap.py`      | Renders and installs the ported keymap for JetBrains targets (used by `install.py`); picks the newest keymap in `source/` (also used by `generate.py`).                                                                                                                                                                                                                                                      |
| 📁&nbsp;&nbsp;`source/`           | Where the resolved keymap (or a hand-exported one) lives.                                                                                                                                                                                                                                                                                |
| 🧪&nbsp;&nbsp;`tests/`            | Unit tests for install-layout discovery, the target picker, JetBrains targets, conflict resolution, layer stacking, and the terminal output.                                                                                                                                                                                                                                     |

> [!NOTE]
> Everything tracked in git is machine-independent. The per-user build outputs
> (`source/*.xml`, `keybindings.generated.json`, `report.md`) are git-ignored
> and regenerated on every run.

---

## 🎛️ Curated layers

`generate.py` does a faithful, mechanical translation of your JetBrains keymap.
The curated layers are the small **human part** on top of it — the place for
the handful of decisions a machine cannot make for you.

| Layer                                         | Applied                      | What it holds                                                                                                                                                                                           |
|-----------------------------------------------|------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 🧱&nbsp;&nbsp;`overrides.jsonc`               | always                       | Keymap- and machine-neutral fixes: extra action mappings, noise drops, `F7` split between Step Into and Next Difference, `F2` next error.                                                               |
| 🪟&nbsp;&nbsp;`layers/windows-keymap.jsonc`   | `--layer windows-keymap`     | For a **Ctrl-based** keymap (`$default`, *Default for XWin*, KDE, GNOME): the terminal keeps `Ctrl + C` / `D` / `R`, and on macOS the stock `Cmd` shortcuts are removed so they don't fire as well.     |
| ⌨️&nbsp;&nbsp;`layers/karabiner-winkeys.jsonc` | `--layer karabiner-winkeys`  | Companion to the [Karabiner `[winkeys]` rules](https://github.com/JtheGunner/karabiner-windows-keyboard-mapping-macos): `Alt + ←/→` word jump, `Home`/`End`, tab switching moved to `Ctrl + Cmd + ←/→`, `Cmd + Shift + Z` redo, terminal `^A`/`^C`/`^Z`/`^Y` for the translated Ctrl keys. |
| 👤&nbsp;&nbsp;*your own file*                 | `--layer path/to/mine.jsonc` | Personal choices (e.g. `Ctrl + Y` = redo). Keep it next to your dotfiles, not in this repo.                                                                                                             |

Layers stack in order: `overrides.jsonc`, then each `--layer` in the order
given. A later layer wins. Its `entries` come later in the file, and VS Code
applies *"last entry wins"*. Its `manualActionCommand` rows replace earlier ones,
and `dropActions` from all layers add up. Without `--layer` you get a plain,
faithful port. `generate.py` tells you when a Ctrl-based keymap on a Mac probably
wants `--layer windows-keymap`.

Every layer is a JSONC object with up to three lists:

| Key                                     | What it does                                                                                                                                                                                   | Typical use                                                                                                     |
|-----------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------|
| 🥇&nbsp;&nbsp;**`entries`**             | Literal VS Code keybinding rules, appended at the **very end** of `keybindings.generated.json`. VS Code applies *"last entry wins"*, so these beat both the generated block and the extension. | Terminal-signal guards, `-cmd+x` removals so a stock macOS shortcut doesn't *also* fire, deliberate deviations. |
| ➕&nbsp;&nbsp;**`manualActionCommand`** | Extra `IntelliJ actionId → VS Code command` pairs. Feeds the generator only.                                                                                                                   | Fill gaps / fix stale rows in the vendored `k--kato` table so **more** of your keymap gets mapped.              |
| 🚫&nbsp;&nbsp;**`dropActions`**         | IntelliJ action ids the generator must **never** emit.                                                                                                                                         | Silence noise and duplicates, or free a key you reassign in `entries`.                                          |

After editing a layer, re-run `./port.py` with the same `--layer` flags (or add
`--skip-resolve` to skip the IDE read).

> [!IMPORTANT]
> Rule of thumb for `when` clauses: only `!editorReadonly` and `!terminalFocus`
> are reliable across the whole VS Code family — avoid `textInputFocus` /
> `editorTextFocus`.

---

## ⚙️ Commands

Everything runs through **`port.py`**. Its flags are flat; it routes each one to
the stage that needs it.

<table>
<tr><th>Command</th><th>What it does</th></tr>

<tr><td>

```sh
./port.py
```

</td><td>

**The default.** Resolve the *active* keymap of the default JetBrains product (PhpStorm), regenerate, then install with the interactive picker.

</td></tr>
<tr><td>

```sh
./port.py --product IntelliJIdea
```

</td><td>

Resolve a different JetBrains IDE. Known values: `PhpStorm`, `IntelliJIdea`,
`WebStorm`, `PyCharm`, `DataGrip`, `GoLand`, `RubyMine`, `CLion`, `Rider`,
`RustRover`, `AndroidStudio`.

</td></tr>
<tr><td>

```sh
./port.py --keymap "macOS"
```

</td><td>

Resolve a *specific* keymap instead of the IDE's active one — a built-in (`Default`, `macOS`, `Visual Studio`, …) or one of your own. Display names are
aliased to their internal names.

</td></tr>
<tr><td>

```sh
./port.py --app "/Applications/WebStorm.app"
```

</td><td>

Point at an explicit install when auto-discovery picks the wrong one or finds
nothing. Accepts a macOS `.app` bundle, a Windows program directory, or a
JetBrains Toolbox folder.

</td></tr>
<tr><td>

```sh
./port.py --config-dir "/path/to/WebStorm2025.2"
```

</td><td>

Point at an explicit IDE **config** directory (the one holding
`options/keymap.xml`), skipping install-based discovery entirely.

</td></tr>
<tr><td>

```sh
./port.py --only Code --only Cursor
```

</td><td>

Install into just these targets (repeatable). VS Code-family names are the
config-folder names: `Code`, `Code - Insiders`, `VSCodium`, `Cursor`, `Windsurf`,
`Antigravity`, `Antigravity IDE`. JetBrains IDEs and Android Studio are named by
config dir (`AndroidStudio2026.2.2`) or product name (`PhpStorm` = every
installed version). Also skips the picker.

One rule for all targets: the name must be the full folder name or the full
product name (the folder name up to its version number); case is ignored.
Partial names do not match: `Code` leaves `Code - Insiders` alone, `PyCharm`
leaves `PyCharmCE` alone, and `PhpStorm2025` matches nothing. IntelliJ IDEA is
`IntelliJIdea` (Ultimate) or `IdeaIC` (Community), not `Idea`. An unknown name
or a JetBrains IDE that is not installed prints a warning listing the targets
found; the other names are still installed.

</td></tr>
<tr><td>

```sh
./port.py --product AndroidStudio --only PhpStorm
```

</td><td>

Port the active Android Studio keymap into PhpStorm. The keymap appears as
`<name> (ported)` under *Settings → Keymap* (restart a running IDE). JetBrains
IDEs are **only** installed when picked or named with `--only`; a run without
a terminal writes to VS Code-family editors only.

</td></tr>
<tr><td>

```sh
./port.py --dry-run
```

</td><td>

Resolve and generate as usual, but only **print** what the installation step would
write — no files touched.

</td></tr>
<tr><td>

```sh
./port.py --file other.json
```

</td><td>

Install a different keybindings file instead of the freshly generated one.

</td></tr>
<tr><td>

```sh
./port.py --layer windows-keymap --layer ~/dotfiles/mine.jsonc
```

</td><td>

Stack curated layers on top of `overrides.jsonc`, in the order given: a bundled
one from `layers/` by name, or your own `.jsonc` file by path. Repeatable.

</td></tr>
<tr><td>

```sh
./port.py --only PhpStorm --resolved source/macOS.resolved.xml
```

</td><td>

Install this resolved keymap into the JetBrains targets instead of the one just
resolved. It does **not** affect the generated keybindings file: `generate.py`
does not evaluate `--resolved`. See
[Which resolved keymap is used](#which-resolved-keymap-is-used).

</td></tr>
<tr><td>

```sh
./port.py --skip-resolve
```

</td><td>

Reuse the existing `source/*.resolved.xml` (or a hand-exported `source/*.xml`)
— no JetBrains IDE needed. Use on an IDE-less machine, or after editing a
curated layer.

</td></tr>
<tr><td>

```sh
./port.py --skip-resolve --resolved source/my-keymap.xml --only PhpStorm
```

</td><td>

Install a **hand-exported** keymap into a JetBrains IDE or Android Studio.
Without `--resolved`, JetBrains targets only look for `source/*.resolved.xml`
and ignore other `.xml` files. The flag does not affect VS Code-family editors.

</td></tr>
<tr><td>

```sh
./port.py --skip-install
```

</td><td>

Stop after `generate.py`. You get `keybindings.generated.json` + `report.md`,
nothing is deployed.

</td></tr>
<tr><td>

```sh
./port.py --sync-vendor
```

</td><td>

Refresh `vendor/kkato/` from the newest installed `k--kato` extension, then
exit. Run after the extension updates so the offline fallback stays current.

</td></tr>
<tr><td>

```sh
./port.py --no-color
```

</td><td>

Plain output without colours. Every script accepts this flag. Setting `NO_COLOR`
to a non-empty value or `TERM=dumb` has the same effect.

</td></tr>
</table>

Each stage also runs on its own, with the same options:

```sh
python3 resolve_keymap.py [--product … --keymap … --app … --config-dir …]
python3 generate.py       [--layer NAME|PATH …]
python3 install.py        [--only NAME … --dry-run --file PATH --resolved PATH]
python3 sync_vendor.py
```

### 🖨️ What a run looks like

Each stage gets its own section, and `port.py` closes with a summary. This is
the end of a `./port.py --dry-run`:

```text
Install (dry run - preview)
------------------------------------------------------------

would write : /home/me/.config/Code/User/keybindings.json   (VS Code)

note: dry run - nothing was installed

Summary
============================================================

resolve     : ok
generate    : ok
install     : preview
keybindings : /home/me/intelli-key-port/keybindings.generated.json
report      : /home/me/intelli-key-port/report.md

ok: [port] done.
```

Messages start with `ok:`, `note:`, `warning:` or `error:`; warnings and errors
go to stderr. Colours appear only on a terminal, so pipes and log files get
plain text.

> [!NOTE]
> By default, the tool is looking for IDEs and config-dirs by itself.<br>
> If you're using `--app` / `--config-dir` that will override discovery entirely.

### Which resolved keymap is used

Resolving more than one keymap (say, PhpStorm's and then Android Studio's) can
leave several `source/*.resolved.xml` files behind. `generate.py` and
`install.py` follow the same rule:

- Files that are not valid XML with a `<keymap>` root are skipped.
- Of the rest, the **newest** (by modification time) is used. If there are
  several, a note on stderr names the file used and the ones ignored.

They differ in two points:

- **`--resolved PATH`** exists only for the install step. It takes precedence over
  the rule and applies to JetBrains targets only. `port.py` passes the keymap it
  just resolved this way, unless you give your own `--resolved` or use
  `--skip-resolve`.
- **Without a usable `*.resolved.xml`**, `generate.py` falls back to a
  hand-exported `source/*.xml`. `install.py` does not: it aborts when a JetBrains
  target is selected (with `--dry-run` it only prints a note).

---

## 🔬 How the translation works

`generate.py` builds a **delta** file. VS Code already ships hundreds of default
bindings and the `k--kato.intellij-idea-keybindings` extension adds a few
hundred more; `keybindings.generated.json` only **adds, removes or overrides**
on top of those. It has two blocks, marked by `// ----` comments:

| Block                                           | Each line                                                                                                                                                                                          |
|-------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 🏗️&nbsp;&nbsp;**generated**                     | One entry per keymap action that has a VS Code command **and** sits on a different key than the VS Code / `k--kato` default for this OS. Keys the shell needs also get `"when": "!terminalFocus"`; suggest-popup commands are scoped to `suggestWidgetVisible` so they never swallow Tab / Enter elsewhere. |
| 🎛️&nbsp;&nbsp;**curated layers&nbsp;`entries`** | One block per layer (`overrides.jsonc`, then each `--layer`), appended **last** so they win.                                                                                                       |

Every run writes a `report.md` that accounts for **all** of it. The figures
below are from the bundled sample keymap — the full output is committed as the **[example report](docs/example-report.md)** (`source/default.xml`, the stock `$default` keymap, 485 actions, no layers):

| `report.md` section                       |  Sample | Meaning                                                                                                                                                                    |
|-------------------------------------------|--------:|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| generated → emitted                       | **124** | actions that became a `keybindings.json` entry                                                                                                                             |
| curated entries                           |   **6** | entries from the curated layers, appended last                                                                                                                             |
| already covered by the layers / extension |  **42** | same key + command already shipped — skipped                                                                                                                               |
| no VS Code command mapping                | **328** | tool windows, most refactorings & navigation — left to VS Code / the extension (on macOS often on `Cmd`, not `Ctrl`; move one with `manualActionCommand`, then regenerate) |
| mouse shortcuts                           |  **14** | `keybindings.json` cannot express mouse bindings                                                                                                                           |
| key could not be translated               |   **0** | an AWT keystroke with no VS Code token                                                                                                                                     |

`report.md` also lists key collisions: resolved by keymap order (earlier action
wins), left unresolved (fix in a layer), or overridden on purpose.

> [!NOTE]
> A shortcut that is **not** in the file is not *"missing"* — it just has no
> custom binding, so the VS Code (or extension) default still applies.

<br>

### 🧱 The `k--kato` extension stays installed

`k--kato.intellij-idea-keybindings` is the base layer in every target editor —
it covers the many IntelliJ actions that have no entry in its own command
table. IntelliKeyPort's output loads **after** it and re-binds everything it
maps to `Ctrl`(PC muscle memory, matching the resolved keymap).
Install it in each editor:

```sh
code   --install-extension k--kato.intellij-idea-keybindings
cursor --install-extension k--kato.intellij-idea-keybindings
```

<br>

### 🌍 Extended / layout keys

Extended key codes (`#100XXXX`) are decoded to their character and mapped to a VS Code **scan-code** token, ensuring keybindings follow the *physical key* across different keyboard layouts.

| Input Character | Physical Key (Scan Code) | Notes / Region          |
|:----------------|:-------------------------|:------------------------|
| `§` / `°`       | `[Backquote]` · macOS: `[IntlBackslash]` | Swiss / German Top-Left |
| `<` / `>`       | `[IntlBackslash]` · macOS: `[Backquote]` | ISO Extra Key           |
| `ä`             | `[Quote]`                | German Umlaut           |
| `ö`             | `[Semicolon]`            | German Umlaut           |
| `ü`             | `[BracketLeft]`          | German Umlaut           |

> [!NOTE]
> **macOS ISO keyboards** report the `§` key and the `<` key with swapped scan codes, so the port swaps the two tokens when it runs on macOS.

> [!NOTE]
> **Adding Missing Keys**  
> `resolve_keymap.py` prints every unmapped `#100XXXX` token it encounters. Add new mappings to `EXTENDED_CHAR_KEY` in `generate.py`.

---

## 🖥️ Platform support

|                           | 🔍 IDE discovery                                                       | 📁 Editor config dirs                                                                                    |
|---------------------------|------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------|
| 🍎&nbsp;&nbsp;**macOS**   | `/Applications` · `~/Applications` · Toolbox                           | `~/Library/Application Support/<editor>/User`                                                            |
| 🪟&nbsp;&nbsp;**Windows** | `Program Files\JetBrains` · `%LOCALAPPDATA%\Programs` · Toolbox        | `%APPDATA%\<editor>\User`                                                                                |
| 🐧&nbsp;&nbsp;**Linux**   | `/opt` · `/usr/local` · `/snap` · `~/Applications` · Toolbox · Flatpak | `~/.config/<editor>/User` ·  Flatpak `~/.var/app/<id>/config/…` · Snap `~/snap/<name>/current/.config/…` |

---

## ⚖️ Known trade-offs

| Key                       | This port                         | Layer               | Note                                                            |
|---------------------------|-----------------------------------|---------------------|-----------------------------------------------------------------|
| `F7`                      | Step Into (debug) / Next Diff     | `overrides.jsonc`   | both from the keymap; no-op outside their context               |
| `Ctrl + Shift + C` / `V`  | terminal: copy / paste            | `windows-keymap`    | the editor keeps whatever the keymap puts there                 |
| `Cmd + C` / `S` / `F` / … | **removed** (macOS)               | `windows-keymap`    | so only the Ctrl binding fires                                  |
| `Alt + ←` / `→`           | word jump (not tab switching)     | `karabiner-winkeys` | tabs move to `Ctrl + Cmd + ←` / `→`                             |
| `Home` / `End`            | line start / end (not smart home) | `karabiner-winkeys` | matches the Karabiner rules; also works in the agent-chat input |
| `Cmd + Shift + Z`         | redo (not in the Antigravity agent panel) | `karabiner-winkeys` | Karabiner sends it for `Ctrl + Y`; the agent chat redoes natively |
| 🖱️ mouse shortcuts        | **not ported**                    | –                   | `keybindings.json` has no mouse bindings — see `report.md`      |

> [!WARNING]
> **Characters typed with Option / AltGr (macOS).** On Swiss / German layouts
> AltGr is `Option`, so `Option + 2` / `3` / `7` type `@` `#` `|`. macOS apps
> cannot tell left from right Option, so a JetBrains shortcut on `Alt + <digit>`
> (the Windows-style tool-window keys) is ported as `alt+<digit>` and swallows
> those characters in VS Code too. Move such shortcuts in your JetBrains keymap
> to a combination that types nothing, then re-run the port.

---

## ✅ Verify after install

Reload each editor window, then spot-check with the **editor** focused (not the
terminal). With the bundled `$default` keymap (or any Ctrl-based one) plus
`--layer windows-keymap`:

| Shortcut                                              | Expected                          |
|-------------------------------------------------------|-----------------------------------|
| `Ctrl + D`                                            | duplicate line                    |
| `Ctrl + W` · `Ctrl + Shift + W`                       | expand · shrink selection         |
| `Ctrl + B` · `Ctrl + Alt + B`                         | go to definition · implementation |
| `Ctrl + Alt + L` · `Ctrl + /`                         | reformat · comment line           |
| `Ctrl + Shift + A` · `Ctrl + N` / `Ctrl + Shift + N`  | Find Action · Go to Class / File  |
| terminal: `Ctrl + C` `Ctrl + D` `Ctrl + R` `Ctrl + P` | still hit the shell               |

---

## 🤝 Contributing

Contributions are welcome — bug reports, new IDE/editor coverage, better action
mappings.

- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>🧭</span><span>**Report a mapping gap.** Run `./port.py` and open `report.md`. If an action you use is under *"No VS Code command mapping"*
  but a VS Code command does exist, add the pair to `manualActionCommand` in `overrides.jsonc` and send a PR.</span></span>
- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>🧠</span><span>**Add a JetBrains product** → extend the `PRODUCTS` table in `resolve_keymap.py`.</span></span>
- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>💻</span><span>**Add an editor** → extend the `EDITORS` table in `install.py`; a new JetBrains IDE also needs its config-dir prefix in `CONFIG_DIR_PREFIXES`.</span></span>
- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>🧪</span><span>**Run the tests** before opening a PR:</span></span>
  ```sh
  python3 -m unittest discover -s tests -v
  ```
- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>🇬🇧</span><span>Keep developer-facing text (code, comments, commit messages) in English.
  Commit messages follow Conventional Commits (`feat:`, `fix:`, `docs:`, …).</span></span>
- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>🚫</span><span>Don't commit the per-user build outputs — they are git-ignored for a reason.</span></span>

---

## 📄 License

Released under the **MIT License** — see [`LICENSE`](LICENSE). MIT is a good fit
here: the project is a thin tool, and the mapping data it bundles under
`vendor/kkato/` is itself MIT-licensed.

---

## 🙏 Credits

- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>💡</span><span>**Inspired by** [vlad-ogol/intellij-keymap-xml-exporter](https://github.com/vlad-ogol/intellij-keymap-xml-exporter)
  — the idea of turning an IntelliJ keymap into something portable.</span></span>
- <span style="display: inline-flex; align-items: flex-start; gap: 10px;"><span>🗺</span><span>**Mapping data**
  from [kasecato/vscode-intellij-idea-keybindings](https://github.com/kasecato/vscode-intellij-idea-keybindings)
  (`k--kato.intellij-idea-keybindings`). Its `ActionIdCommandMapping.json` and
  `KeystrokeKeyMapping.json` do the heavy lifting of matching IntelliJ actions
  and AWT keystrokes to their VS Code equivalents — without them this would have
  been a slog.</span></span>

<div align="center">
<sub>Built for people who switch editors more often than they switch keymaps.</sub>
</div>
