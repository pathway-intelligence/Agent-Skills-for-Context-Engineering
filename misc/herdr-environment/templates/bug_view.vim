" bug_view.vim — stacked split for explaining a code bug to the user.
" Usage: edit the 3 marked spots, then launch in a HERDR pane:
"   nvim -S /tmp/bug_view.vim
" Layout: annotation buffer (a plain .txt you wrote) on TOP, source BELOW,
" cursor on the buggy line, line flagged with a sign + inline virtual-text.

" --- EDIT 1: path to your annotation text file (the human-readable writeup) ---
edit /tmp/bug_annotation.txt

" --- EDIT 2: path to the source file with the bug ---
belowright split /ABSOLUTE/PATH/TO/source_file.py

" --- EDIT 3: the buggy line number (used twice below) ---
460
normal! zz

syntax on
sign define bug text=>> texthl=ErrorMsg linehl=CursorLine
" sign place uses the same file path as EDIT 2 and line = EDIT 3
sign place 1 line=460 name=bug file=/ABSOLUTE/PATH/TO/source_file.py

lua << EOF
local ns  = vim.api.nvim_create_namespace('bug')
local buf = vim.api.nvim_get_current_buf()
-- line is 0-indexed here: EDIT 3 minus 1
vim.api.nvim_buf_set_extmark(buf, ns, 459, 0, {
  virt_text = {{'  <- BUG: short label of what is wrong here. See top pane.', 'ErrorMsg'}},
  virt_text_pos = 'eol',
})
EOF

" give the source pane more room than the annotation
wincmd k
resize 22
wincmd j
