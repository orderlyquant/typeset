-- Pandoc path only. render.py compiles the .typ from a staging folder with
-- --root at the filesystem anchor, so relative image paths would resolve
-- against the staging folder. Prefix them with the document's folder, given
-- root-relative in TYPESET_DOC_DIR (e.g. "/Users/me/notes").

local doc_dir = os.getenv("TYPESET_DOC_DIR")

function Image(el)
  if not doc_dir then return nil end
  local src = el.src
  -- leave absolute paths and URLs (scheme:..., including Windows drive letters) alone
  if src:match("^[/\\]") or src:match("^%a[%w+.-]*:") then return nil end
  el.src = doc_dir:gsub("/$", "") .. "/" .. src:gsub("\\", "/")
  return el
end
