# typeset

Render Markdown and Quarto (`.md` / `.qmd`) to well-set PDFs with Typst. One repo that is also a skill folder: Claude reads it from `~/.claude/skills/typeset/`, Codex from `~/.agents/skills/typeset/`, both pointing at the same clone.

## Install

Needs Git, Python 3, and Quarto or Pandoc (Typst is bundled via the `typst` Python package if no CLI is installed).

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

The installer links the clone into both skill folders and installs Python dependencies. Set `TYPESET_HOME` to use a location other than `~/.typeset`.

Python on Windows without admin rights: use the python.org per-user installer (untick "Install for all users", tick "Add python.exe to PATH").

Update: `cd ~/.typeset && git pull`.

Check the setup: `python ~/.typeset/scripts/doctor.py`.

## Cloud / agent sandboxes

With a token in the `GITHUB_TOKEN` environment variable:

```sh
git clone https://$GITHUB_TOKEN@github.com/orderlyquant/typeset ~/.typeset
git -C ~/.typeset remote set-url origin https://github.com/orderlyquant/typeset   # drop the token from .git/config
sh ~/.typeset/install/install.sh
```

Chat sandboxes that take an uploaded skill: run `python scripts/build-zip.py` to produce `dist/typeset.zip` and upload that.

## Use

```sh
python scripts/new.py "Weekly note"                  # note.md from the concourse template
python scripts/new.py "Q3 review" --kind qmd         # Quarto report (R; --lang python for Python)
python scripts/render.py note.md                     # writes note.pdf
python scripts/render.py note.md --template equity
python scripts/templates.py                          # list templates
```

Or just ask the agent: "make a PDF of this", "new report called Q3 review".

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

- Under Quarto, images must live in the document's folder or below it; `../` image paths fail because Quarto fixes Typst's root to the project folder. The Pandoc fallback handles `../` images.
- The Pandoc fallback compiles with Typst's root at the filesystem/drive root so relative images resolve. A raw `{=typst}` block in an untrusted document could therefore read local files, so only render documents you trust.
- Characters missing from every font in a chain (rare symbols, emoji) may fall back to another font; render prints a warning naming it. On a machine with no font for that character it shows as a box.
- Offline sandboxes are not supported in v1 (they need internet for the pip fallback).
- Writing templates have no page numbers; the report template numbers pages.

## Development

```sh
pip install -r requirements-dev.txt
python3 -m pytest
```
