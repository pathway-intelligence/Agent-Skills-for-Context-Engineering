-- ════════════════════════════════════════════════════════════════════════
--  bug_view.lua — annotated, Lua-driven bug walkthrough for nvim
--  Launch:  nvim -u NONE --cmd "set rtp+=/dev/null" -c "luafile /tmp/bug_view.lua"
--  (we actually source it from a tiny .vim shim so `-S` works cleanly)
-- ════════════════════════════════════════════════════════════════════════

local MAPPER = "/Users/akash/Desktop/pathway/pathway-agents/data-pipelines/purchases/marginedge/map_orders_to_supabase.py"
local DACCESS = "/Users/akash/Desktop/pathway/pathway-agents/data-pipelines/api/data_access.py"

-- ── custom highlight groups (clear, high-contrast) ──────────────────────
local function hl(name, opts) vim.api.nvim_set_hl(0, name, opts) end
hl("BugTitle",   { fg = "#ff5f5f", bold = true })
hl("BugBad",     { fg = "#ff8787", bold = true })
hl("BugGood",    { fg = "#5fd75f", bold = true })
hl("BugStep",    { fg = "#5fafff", bold = true })
hl("BugDim",     { fg = "#8a8a8a", italic = true })
hl("BugKey",     { fg = "#ffd75f", bold = true })
hl("BugFlowLine",{ bg = "#3a1a1a" })

vim.o.number = true
vim.o.signcolumn = "yes:2"
vim.o.cursorline = true
vim.cmd("syntax on")

-- ── open the two source files in a stacked layout ───────────────────────
-- top: mapper (the origin).  bottom: data_access (the missed safety net).
vim.cmd("edit " .. MAPPER)
local map_buf = vim.api.nvim_get_current_buf()
vim.cmd("belowright split " .. DACCESS)
local da_buf = vim.api.nvim_get_current_buf()

local ns = vim.api.nvim_create_namespace("bug_walkthrough")

-- ── sign for the offending lines ────────────────────────────────────────
vim.fn.sign_define("BugHere",  { text = "▶▶", texthl = "BugBad",  linehl = "BugFlowLine" })
vim.fn.sign_define("BugSkip",  { text = "⊘",  texthl = "BugKey",  linehl = "BugFlowLine" })

-- ════════════════════════════════════════════════════════════════════════
--  1) MAPPER buffer — line 460 is where NULL is born
-- ════════════════════════════════════════════════════════════════════════
vim.fn.sign_place(1, "bug", "BugHere", map_buf, { lnum = 460, priority = 20 })

-- multi-line virtual block hanging off line 460
vim.api.nvim_buf_set_extmark(map_buf, ns, 459, 0, {
  virt_lines = {
    {{ "        ┌─ ① ORIGIN OF THE BUG ─────────────────────────────────", "BugTitle" }},
    {{ "        │ quantity comes from line_item.get('quantity') (L420).",   "BugDim" }},
    {{ "        │ MarginEdge credits / unit-less charges leave it BLANK.",  "BugDim" }},
    {{ "        │ ", "BugDim" }, { "_is_numeric(blank) → False → writes None", "BugBad" }},
    {{ "        │ ", "BugDim" }, { "case_purchase_quantity = None", "BugBad" }, { "  ← travels to DB", "BugDim" }},
    {{ "        └────────────────────────────────────────────────────────", "BugTitle" }},
  },
  virt_lines_above = false,
})

-- diagnostic on the exact column of `None`
local map_line = vim.api.nvim_buf_get_lines(map_buf, 459, 460, false)[1] or ""
local none_col = map_line:find("else None") or 0
vim.diagnostic.set(ns, map_buf, {{
  lnum = 459, col = (none_col > 0 and none_col + 4 or 0),
  end_lnum = 459, end_col = #map_line,
  severity = vim.diagnostic.severity.ERROR,
  source = "bug-trace",
  message = "NULL written into a NOT NULL column (purchases_actual.case_purchase_quantity). "
         .. "Verified in live DB: is_nullable = NO. This is the root cause.",
}})

-- ════════════════════════════════════════════════════════════════════════
--  2) DATA_ACCESS buffer — line 1095 is where the safety net SKIPS the NULL
-- ════════════════════════════════════════════════════════════════════════
vim.fn.sign_place(2, "bug", "BugSkip", da_buf, { lnum = 1095, priority = 20 })

vim.api.nvim_buf_set_extmark(da_buf, ns, 1094, 0, {
  virt_lines = {
    {{ "            ┌─ ② WHY THE SAFETY NET MISSES IT ───────────────────", "BugStep" }},
    {{ "            │ insert_purchases only rewrites this col for 'pack'", "BugDim" }},
    {{ "            │ SKUs — and here it ", "BugDim" }, { "explicitly `continue`s on None", "BugBad" }},
    {{ "            │ instead of coalescing. So the NULL sails through.", "BugDim" }},
    {{ "            │ ", "BugDim" }, { "FIX (B): row['case_purchase_quantity'] = pack_qty or 0", "BugGood" }},
    {{ "            └────────────────────────────────────────────────────", "BugStep" }},
  },
})

vim.diagnostic.set(ns, da_buf, {{
  lnum = 1094, col = 0, end_lnum = 1095, end_col = 30,
  severity = vim.diagnostic.severity.WARN,
  source = "bug-trace",
  message = "Bleed-stop backstop goes here: coalesce None → 0 before insert.",
}})

-- show virtual text inline + signs in gutter
vim.diagnostic.config({
  virtual_text = { prefix = "✗", spacing = 2 },
  signs = true, underline = true, severity_sort = true,
})

-- ════════════════════════════════════════════════════════════════════════
--  3) Floating summary panel — the full chain + blast radius + the ask
-- ════════════════════════════════════════════════════════════════════════
local summary = {
  " BUG: ingestion loops dead-letter forever ",
  "",
  " DATA FLOW (red signs mark each hop):",
  "   ① mapper L460        case_purchase_quantity = None",
  "          │",
  "          ▼",
  "   ② data_access L1095  `if pack_qty is None: continue`  (skips, doesn't fix)",
  "          │",
  "          ▼",
  "   ③ DB INSERT          NOT NULL violation → pg error 23502",
  "          │",
  "          ▼",
  "   ④ worker             retry ×5 → status=dlq  (stuck forever)",
  "",
  " BLAST RADIUS: 24 jobs in DLQ / 7d  (16 process_invoice + 8 marginedge)",
  " HEALTHY: SKU-validation loop (its 1 error was a transient Supabase 521)",
  "",
  " FIX:  B) coalesce None→0 now (unsticks 24)  then  A) decide credit semantics",
  "",
  " YOUR CALL: blank qty →  1) coalesce 0   2) skip row   4) bleed-stop now ",
  "",
  " (press q to close this panel; both source lines are flagged below)",
}
local width, height = 0, #summary
for _, l in ipairs(summary) do width = math.max(width, #l) end
local fbuf = vim.api.nvim_create_buf(false, true)
vim.api.nvim_buf_set_lines(fbuf, 0, -1, false, summary)
vim.bo[fbuf].modifiable = false
local fwin = vim.api.nvim_open_win(fbuf, false, {
  relative = "editor", anchor = "NE",
  row = 1, col = vim.o.columns - 2,
  width = width + 2, height = height,
  style = "minimal", border = "rounded", title = " bug walkthrough ", title_pos = "center",
})
vim.api.nvim_buf_add_highlight(fbuf, ns, "BugTitle", 0, 0, -1)
vim.api.nvim_buf_add_highlight(fbuf, ns, "BugBad", 11, 0, -1)
vim.api.nvim_buf_add_highlight(fbuf, ns, "BugKey", 18, 0, -1)
vim.keymap.set("n", "q", function() pcall(vim.api.nvim_win_close, fwin, true) end, { buffer = fbuf })

-- ── land the cursor on the origin line, centered ────────────────────────
vim.cmd("wincmd t")          -- top window = mapper
vim.api.nvim_win_set_cursor(0, { 460, 0 })
vim.cmd("normal! zz")
vim.cmd("resize 18")
print("bug walkthrough loaded — ① mapper L460 (top), ② data_access L1095 (bottom), summary float top-right")
