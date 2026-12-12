// typeset core: shared page, text, quote, footnote and title-block styling.
// Templates import this and call `typeset-base` with their own size/margin/leading.
// Must stay valid on typst 0.13 (Quarto's bundled compiler) and 0.14.

// Pandoc renders `---` as horizontalrule; in typeset documents it means "new page".
#let horizontalrule = pagebreak()

// Content on landscape page(s); used by the `::: {.landscape}` filter.
#let landscape(body) = page(flipped: true, body)

#let typeset-default-fonts = (
  body: ("Concourse T3", "Source Serif 4", "Libertinus Serif",),
  quote: ("Concourse T3", "Source Serif 4", "Libertinus Serif",),
  heading: ("Concourse T3", "Source Serif 4", "Libertinus Serif",),
  table: ("Concourse T3", "Source Serif 4", "Libertinus Serif",),
  code: ("DejaVu Sans Mono",),
  math: ("New Computer Modern Math",),
)

#let typeset-title-block(title, subtitle, author, date, fonts) = {
  set par(justify: false)
  block(width: 100%, below: 2em, {
    text(font: fonts.heading, size: 1.6em, weight: "bold", hyphenate: false, title)
    if subtitle != none {
      v(0.4em, weak: true)
      text(font: fonts.heading, size: 1.15em, style: "italic", hyphenate: false, subtitle)
    }
    let byline = (author, date).filter(x => x != none)
    if byline.len() > 0 {
      v(0.8em, weak: true)
      text(size: 0.9em, byline.join[ · ])
    }
  })
}

#let typeset-base(
  title: none,
  subtitle: none,
  author: none,
  date: none,
  fonts: (:),
  paper: "us-letter",
  size: 13.5pt,
  margin: (x: 1.6in, y: 1.5in),
  leading: 0.85em,
  options: (:),
  body,
) = {
  let fonts = typeset-default-fonts + fonts

  set text(font: fonts.body, ligatures: true, size: size)
  set page(paper: paper, margin: margin)
  set par(justify: true, leading: leading)

  set quote(block: true)
  show quote: set pad(x: 1em)
  show quote: set text(font: fonts.quote)

  show heading: set text(font: fonts.heading, hyphenate: false)
  show table: set text(font: fonts.table, number-width: "tabular", number-type: "lining")
  show raw: set text(font: fonts.code)
  show math.equation: set text(font: fonts.math)
  show link: underline

  set footnote.entry(gap: 0.6em, separator: line(length: 30%, stroke: 0.5pt))
  show footnote.entry: set text(size: 9.5pt)
  show footnote.entry: set par(leading: 0.6em)

  if title != none {
    typeset-title-block(title, subtitle, author, date, fonts)
  }

  body
}
