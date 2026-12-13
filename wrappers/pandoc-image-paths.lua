-- Pandoc path only. render.py compiles the .typ from a staging folder with
-- --root at the filesystem anchor, so relative image paths would resolve
-- against the staging folder. Prefix them with the document's folder, given
-- root-relative in the `typeset-doc-dir` metadata (e.g. "/Users/me/notes").
-- Metadata rather than an environment variable: on Windows Lua's os.getenv
-- returns the ANSI code page, which mangles non-ASCII folder names.

local doc_dir = nil

local function Meta(meta)
  if meta["typeset-doc-dir"] ~= nil then
    doc_dir = pandoc.utils.stringify(meta["typeset-doc-dir"])
  end
end

local function Image(el)
  if not doc_dir then return nil end
  local src = el.src
  -- leave absolute paths and URLs (scheme:..., including Windows drive letters) alone
  if src:match("^[/\\]") or src:match("^%a[%w+.-]*:") then return nil end
  el.src = doc_dir:gsub("/$", "") .. "/" .. src:gsub("\\", "/")
  return el
end

-- Read the metadata first, then rewrite images.
return { { Meta = Meta }, { Image = Image } }
