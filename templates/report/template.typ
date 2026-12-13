// Report: data reports from R/Python — numbered figures, light tables, shaded code.
#import "../_core/base.typ": *

#let typeset-doc(
  title: none,
  subtitle: none,
  author: none,
  date: none,
  fonts: (:),
  paper: "us-letter",
  options: (:),
  body,
) = {
  set figure(numbering: "1")
  // No grid; the header/bottom table.hline rules Pandoc emits still draw.
  set table(stroke: none, inset: (x: 0.5em, y: 0.35em))
  show raw.where(block: true): it => block(
    fill: luma(96%), inset: 0.6em, radius: 2pt, width: 100%, it,
  )

  typeset-base(
    title: title,
    subtitle: subtitle,
    author: author,
    date: date,
    fonts: fonts,
    paper: paper,
    size: 11pt,
    margin: 1in,
    leading: 0.75em,
    page-numbering: "1",
    options: options,
    body,
  )
}
