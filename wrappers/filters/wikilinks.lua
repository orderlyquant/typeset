-- Replace Obsidian wikilinks: [[target]] -> target, [[target|alias]] -> alias.
-- Wikilinks may be split across Str/Space inlines, so contiguous runs are
-- flattened to text before matching. Only Para/Plain are processed.

local function text_of(il)
  if il.t == "Str" then
    return il.text
  elseif il.t == "Space" or il.t == "SoftBreak" then
    return " "
  end
  return nil
end

local function rewrite(s)
  s = s:gsub("%[%[([^%]|]*)|([^%]]*)%]%]", "%2")
  s = s:gsub("%[%[([^%]|]*)%]%]", "%1")
  return s
end

local function process(inlines)
  local out = pandoc.List()
  local i, n = 1, #inlines
  while i <= n do
    local il = inlines[i]
    if il.t == "Str" and il.text:find("[[", 1, true) then
      local buf, j, closed = {}, i, false
      while j <= n do
        local t = text_of(inlines[j])
        if t == nil then break end
        buf[#buf + 1] = t
        if t:find("]]", 1, true) then closed = true break end
        j = j + 1
      end
      if closed then
        out:insert(pandoc.Str(rewrite(table.concat(buf))))
        i = j + 1
      else
        out:insert(il)
        i = i + 1
      end
    else
      out:insert(il)
      i = i + 1
    end
  end
  return out
end

function Para(el)
  el.content = process(el.content)
  return el
end

function Plain(el)
  el.content = process(el.content)
  return el
end
