# typeset

Render Markdown and Quarto (`.md` / `.qmd`) to well-set PDFs with Typst. One repo that is also a skill folder: Claude reads it from `~/.claude/skills/typeset/`, Codex from `~/.agents/skills/typeset/`, both pointing at the same clone.

## Install

Needs Git, Python 3, and Quarto or Pandoc (Typst is bundled via the `typst` Python package if no CLI is installed).

Quarto doesn't have to be on your PATH. typeset also finds the copy bundled with Positron or RStudio, and a standard Quarto install, on its own. If yours lives somewhere else, set `QUARTO_PATH` to the `quarto` executable (PowerShell: `$env:QUARTO_PATH = "C:\path\to\quarto.exe"`). Quarto brings its own Typst, so you don't need a separate Typst install. `doctor.py` shows what it found.

macOS / Linux:

```sh
git clone https://github.com/orderlyquant/typeset ~/.typeset
sh ~/.typeset/install/install.sh
```

Windows (PowerShell):

```powershell
git clone https://github.com/orderlyquant/typeset $HOME\.typeset
& $HOME\.typeset\install\install.ps1
```

If PowerShell refuses to run the script, use `powershell -NoProfile -ExecutionPolicy Bypass -File $HOME\.typeset\install\install.ps1`.

The repo is private, so `git clone` over HTTPS needs a credential: run `gh auth login` once, or sign in through Git Credential Manager (bundled with Git for Windows).

The installer links the clone into both skill folders and installs Python dependencies. Set `TYPESET_HOME` to use a location other than `~/.typeset`.

Python on Windows without admin rights: use the python.org installer, choose "Install for me only" (no admin) and tick "Add python.exe to PATH". The installer skips the Microsoft Store `python` stub and tells you if it finds no working Python.

R charts in `.qmd` reports on macOS: Quarto asks R for SVG charts, and on a Mac R draws SVG through XQuartz. Install it once with `brew install --cask xquartz` (or from xquartz.org) and log out and back in. `doctor.py` warns if R can't draw SVG. Windows and Linux need nothing extra.

Update: `cd ~/.typeset && git pull`.

Check the setup: `python ~/.typeset/scripts/doctor.py`.

## Cloud / agent sandboxes

With a token in the `GITHUB_TOKEN` environment variable:

```sh
git clone https://$GITHUB_TOKEN@github.com/orderlyquant/typeset ~/.typeset
git -C ~/.typeset remote set-url origin https://github.com/orderlyquant/typeset   # drop the token from .git/config
sh ~/.typeset/install/install.sh
python3 -m pip install -r ~/.typeset/requirements.txt typst pypandoc_binary   # render engine; cloud images have no Quarto/Pandoc
```

Chat sandboxes that take an uploaded skill: run `python ~/.typeset/scripts/build-zip.py` to produce `~/.typeset/dist/typeset.zip` and upload that. The zip includes only `fonts/` folders that carry an `OFL.txt` (the shipped Source Serif 4); any other font is skipped with a note, so licensed fonts you drop into `fonts/` are never uploaded.

## Use

Run these from any folder. New documents are created in the current folder (or `--dir DIR`), and PDFs are written next to the source.

```sh
python ~/.typeset/scripts/new.py "Weekly note"                   # 2026-12-12_weekly-note.md, concourse template
python ~/.typeset/scripts/new.py "Q3 review" --kind qmd          # Quarto report (R; --lang python for Python)
python ~/.typeset/scripts/new.py "Weekly note" --dir ~/notes     # create it somewhere else
python ~/.typeset/scripts/render.py 2026-12-12_weekly-note.md    # writes 2026-12-12_weekly-note.pdf
python ~/.typeset/scripts/render.py note.md --template equity
python ~/.typeset/scripts/templates.py                           # list templates
python ~/.typeset/scripts/doctor.py                              # engines and fonts on this machine
```

On Windows PowerShell, write the path as `$HOME\.typeset\scripts\new.py` (PowerShell doesn't expand `~` for `python`). If `python` isn't found on a Mac, use `python3`.

Or just ask the agent: "make a PDF of this", "new report called Q3 review".

## Writing for typeset

Plain Markdown plus a few conventions (all work in `.md` and `.qmd`, on both engines):

- **Quote attribution:** end a block quote with a line starting with an em dash, `— Source`:

  ```markdown
  > The unexamined life is not worth living.
  > — Socrates, Apology
  ```

- **Landscape page:** wrap content in a fenced div, `::: {.landscape}` ... `:::`. Handy for wide tables.
- **Page break:** a `---` line is a page break, not a rule. Always leave a blank line after it. `---` followed straight by text is read as a YAML block, so render stops with a message naming the line (your file is never rewritten).
- **Front matter:** `title`, `subtitle`, `author`, `date`, plus the typeset keys:
  - `template: equity` picks a template (`--template` on the command line wins).
  - `fonts: { body: "Source Serif 4" }` puts a font first for a role. A single name or a list both work; an empty `fonts:` means no overrides.
  - `template-options: { key: value }` passes options to the template (`options:` also works). No shipped template reads any yet.
- **Wikilinks:** `[[Note]]` prints as `Note` and `[[Note|alias]]` as `alias`, as plain text with no link. Embeds (`![[...]]`) and callouts are not supported.
- **Images:** keep them in the document's folder or below. A `../` image path needs `--engine pandoc`.

An existing `<name>.typ` beside the source is left alone: it is moved aside during the render and put back. With `--keep-typ` the kept file is then named `<name>.typeset.typ`.

## Adding templates

Create `templates/<name>/` with:

- `template.yml`: `name`, `family` (`writing` or `report`), `description`, optional `fonts:` and `options:`.
- `template.typ`: `#import "../_core/base.typ": *`, then define `typeset-doc(title:, subtitle:, author:, date:, fonts:, paper:, options:, body)`, usually delegating to `typeset-base(...)`. `templates/equity/` is the smallest example.

It shows up in `templates.py` with no registration step.

## Fonts

Font chains per role (`body`, `quote`, `heading`, `table`, `code`, `math`) are in `config/fonts.yml`; the first installed font in each chain is used. Override for one template in its `template.yml` (`fonts:`) or for one document in front matter:

```yaml
fonts: { body: ["Source Serif 4"] }
```

Overrides are tried before the defaults. Fonts placed in `fonts/` are picked up automatically. Licensed fonts (Concourse T3, Equity) are never in the repo; install them yourself where licensed. Elsewhere Source Serif 4 (shipped) and Libertinus Serif (built into Typst) are used.

## Known limitations

- Under Quarto, images must live in the document's folder or below it; `../` image paths fail because Quarto fixes Typst's root to the project folder. Use `--engine pandoc` for `../` images.
- A document inside a Quarto project (a `_quarto.yml` in a parent folder) picks up that project's settings. If the project sets `output-dir`, the PDF is written there and `render.py` prints that path; if it cannot find the PDF it names the `_quarto.yml`.
- The Pandoc fallback compiles with Typst's root at the filesystem/drive root so relative images resolve. A raw `{=typst}` block in an untrusted document could therefore read local files, so only render documents you trust.
- Characters missing from every font in a chain (rare symbols, emoji) may fall back to another font; render prints a warning naming it. On a machine with no font for that character it shows as a box.
- Offline sandboxes are not supported in v1 (they need internet for the pip fallback).
- Writing templates have no page numbers; the report template numbers pages.
- R charts on a Mac without XQuartz fail with "failed to load cairo DLL". Install XQuartz (see Install), or set `fig-format: png` in the document's front matter to get raster charts instead.

## Development

```sh
pip install -r requirements-dev.txt
python3 -m pytest
```
