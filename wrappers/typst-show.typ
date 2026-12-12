#show: typeset-doc.with(
$if(title)$  title: [$title$],$endif$
$if(subtitle)$  subtitle: [$subtitle$],$endif$
$if(author)$  author: [$for(author)$$author$$sep$, $endfor$],$endif$
$if(date)$  date: [$date$],$endif$
  fonts: $if(typeset-fonts)$(
$for(typeset-fonts/pairs)$    $it.key$: ($for(it.value)$"$it$",$endfor$),
$endfor$  )$else$(:)$endif$,
  options: $if(typeset-options)$(
$for(typeset-options/pairs)$    "$it.key$": "$it.value$",
$endfor$  )$else$(:)$endif$,
)
