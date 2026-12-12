// Concourse: long-form writing — notes, letters, reading copies.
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
) = typeset-base(
  title: title,
  subtitle: subtitle,
  author: author,
  date: date,
  fonts: fonts,
  paper: paper,
  size: 13.5pt,
  margin: (x: 1.6in, y: 1.5in),
  leading: 0.85em,
  options: options,
  body,
)
