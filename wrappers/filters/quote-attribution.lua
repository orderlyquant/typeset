-- Turn a trailing "— Source" line of a block quote into #quote(attribution: ...).

local EM = "\u{2014}"

local function render(blocks)
  local s = pandoc.write(pandoc.Pandoc(blocks), "typst")
  return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

-- Split inlines at the last break followed by an em-dash Str.
-- Returns content_inlines, attribution_inlines or nil.
local function split_inlines(inlines)
  for i = #inlines, 1, -1 do
    local t = inlines[i].t
    if t == "SoftBreak" or t == "LineBreak" then
      local k = i + 1
      if inlines[k] and inlines[k].t == "Space" then k = k + 1 end
      local s = inlines[k]
      if s and s.t == "Str" and s.text:sub(1, #EM) == EM then
        local attr = pandoc.List()
        local rest = s.text:sub(#EM + 1)
        if rest ~= "" then attr:insert(pandoc.Str(rest)) end
        for m = k + 1, #inlines do attr:insert(inlines[m]) end
        -- drop a leading space left after the dash
        if attr[1] and attr[1].t == "Space" then attr:remove(1) end
        local content = pandoc.List()
        for m = 1, i - 1 do content:insert(inlines[m]) end
        return content, attr
      end
    end
  end
  return nil
end

-- A paragraph that is only "— Source": returns attribution inlines or nil.
local function whole_attribution(inlines)
  local s = inlines[1]
  if s and s.t == "Str" and s.text:sub(1, #EM) == EM then
    local attr = pandoc.List()
    local rest = s.text:sub(#EM + 1)
    if rest ~= "" then attr:insert(pandoc.Str(rest)) end
    for m = 2, #inlines do attr:insert(inlines[m]) end
    if attr[1] and attr[1].t == "Space" then attr:remove(1) end
    return attr
  end
  return nil
end

function BlockQuote(el)
  if FORMAT ~= "typst" then return nil end
  local n = #el.content
  local last = el.content[n]
  if not last or (last.t ~= "Para" and last.t ~= "Plain") then return nil end

  local blocks = pandoc.List()
  for i = 1, n - 1 do blocks:insert(el.content[i]) end
  local attr

  local content, a = split_inlines(last.content)
  if content then
    attr = a
    if #content > 0 then blocks:insert(pandoc.Para(content)) end
  elseif n > 1 then
    attr = whole_attribution(last.content)
  end
  if not attr then return nil end

  local attr_s = render({ pandoc.Plain(attr) })
  local body_s = render(blocks)
  return pandoc.RawBlock("typst",
    "#quote(block: true, attribution: [" .. attr_s .. "])[" .. body_s .. "]")
end
