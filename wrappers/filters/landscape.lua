-- Wrap Div.landscape in the #landscape[...] helper from templates/_core/base.typ.
function Div(el)
  if FORMAT ~= "typst" or not el.classes:includes("landscape") then
    return nil
  end
  local out = pandoc.List({ pandoc.RawBlock("typst", "#landscape[") })
  out:extend(el.content)
  out:insert(pandoc.RawBlock("typst", "]"))
  return out
end
