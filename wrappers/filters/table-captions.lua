-- Give a captioned table without a label one (tbl-typeset-N).
-- Quarto drops the caption of an unlabelled table in Typst output; a tbl- label makes it a
-- numbered table float, which Pandoc renders the same way. Runs at Quarto's pre-ast stage.
local n = 0

function Table(el)
  if el.identifier ~= "" or #el.caption.long == 0 then
    return nil
  end
  n = n + 1
  el.identifier = "tbl-typeset-" .. n
  return el
end
