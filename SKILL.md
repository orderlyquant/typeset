---
name: typeset
description: Render Markdown or Quarto (.md/.qmd) files to a typeset PDF with Typst, start a new note or report, list available templates, and check fonts and engines. Use when the user says "make a PDF", "typeset this", "render this to PDF", "new note called ...", "new report called ...", or "what templates do I have".
---

# typeset

Turns `.md` / `.qmd` files into PDFs via Typst. Everything runs locally; never upload documents anywhere.

Resolve `<skill dir>` from this file's own location (e.g. `~/.claude/skills/typeset` or `~/.agents/skills/typeset`). Use `python3` if `python` is missing (on Windows, `py`).

## Commands

- Render: `python "<skill dir>/scripts/render.py" FILE [--template NAME] [--engine quarto|pandoc] [--keep-typ]`
  - Writes `FILE.pdf` beside the source. Template precedence: `--template`, then front matter `template:`, then by file type (`.md` -> concourse, `.qmd` -> report). Engine is auto-picked (Quarto, else Pandoc).
- New document: `python "<skill dir>/scripts/new.py" "TITLE" [--kind md|qmd] [--template NAME] [--lang r|python] [--dir DIR]`
  - "new note called X" -> `--kind md`; "new report called X" -> `--kind qmd` (R unless the user says Python). Create it in the current folder unless told otherwise.
- List templates: `python "<skill dir>/scripts/templates.py"` (name, family, description).
- Check setup: `python "<skill dir>/scripts/doctor.py"` (engines found, font chain resolution per role).

## Writing for typeset

- Quote attribution: last line of a block quote starts with an em dash, `> — Source`.
- Landscape page: `::: {.landscape}` ... `:::`.
- `---` is a page break, not a rule. Always put a blank line after it; `---` straight above text is read as YAML and render fails with the line number. Never "fix" the user's file silently.
- Front matter: `template: NAME`, `fonts: { body: "Font Name" }` (string or list, prepended to the chain), `template-options: { k: v }` (`options:` also works).
- Wikilinks `[[Note]]` / `[[Note|alias]]` become plain text. No embeds or callouts.
- Images must be in the document's folder or below; for `../` images use `--engine pandoc`.
- An existing `NAME.typ` beside the source is preserved; with `--keep-typ` the kept file is `NAME.typeset.typ` (render prints `Kept: path`).

## Rules

- Report render warnings verbatim (e.g. a character falling back to another font), plus the output PDF path.
- If render fails with `EngineError` and it suggests a pip install, ask the user before installing anything. Never pip install unprompted.
- Do not edit templates, `config/`, or this skill's files unless the user asks.
- Only render documents the user trusts (the Pandoc fallback can read local files via raw Typst blocks).

## Adding a template

1. Create `templates/<name>/template.yml`: `name`, `family` (`writing` or `report`), `description`, optional `fonts:` (per-role chains, prepended to the defaults) and `options:`.
2. Create `templates/<name>/template.typ` that starts with `#import "../_core/base.typ": *` and defines `typeset-doc(title:, subtitle:, author:, date:, fonts:, paper:, options:, body)`, normally by calling `typeset-base(...)` (see `templates/equity/template.typ`).
3. It appears in `templates.py` automatically. Verify by rendering a sample with `--template <name>`.

## Fonts

Default chains per role (`body`, `quote`, `heading`, `table`, `code`, `math`) live in `config/fonts.yml`; first installed font wins. Override per document with front matter `fonts: { body: ["Font Name"] }`, or per template in `template.yml`. Fonts shipped in `fonts/` are used automatically. Run `doctor.py` to see what resolves.
