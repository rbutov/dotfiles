-- The base editor starts offline. Run :WorkPlugins once for the optional tools.
vim.g.mapleader = " "
local o = vim.opt
o.number = true
o.relativenumber = true
o.termguicolors = true
o.cursorline = true
o.splitright = true
o.splitbelow = true
o.ignorecase = true
o.smartcase = true
o.scrolloff = 5
o.signcolumn = "yes"
o.expandtab = true
o.shiftwidth = 2
o.tabstop = 2
o.undofile = true
o.timeoutlen = 450
o.completeopt = { "menuone", "noselect" }

local function map(key, action, label)
  vim.keymap.set("n", key, action, { silent = true, desc = label })
end

map("<leader>w", "<cmd>write<cr>", "Save")
map("<leader>e", "<cmd>Explore<cr>", "Browse files")
map("<leader>q", "<cmd>copen<cr>", "Quickfix")
map("<leader>t", "<cmd>belowright split | terminal<cr>i", "Shell")
map("<leader>gl", "<cmd>tabnew | terminal lazygit<cr>i", "Lazygit")
map("<Esc>", "<cmd>nohlsearch<cr>", "Clear search highlight")
for _, key in ipairs({ "h", "j", "k", "l" }) do
  map("<C-" .. key .. ">", "<C-w>" .. key, "Focus split")
end

vim.api.nvim_create_autocmd("TextYankPost", {
  callback = function() (vim.hl or vim.highlight).on_yank({ timeout = 120 }) end,
})

local specs = {
  { src = "https://github.com/folke/snacks.nvim", version = "c3c86b1f7bd0b5da81f04d6a36b137ae50f2f44e" },
  { src = "https://github.com/stevearc/conform.nvim", version = "d016443b1275c990cb7b278777e1129ee403191f" },
  { src = "https://github.com/lewis6991/gitsigns.nvim", version = "18afa45c4ca6dc8aaf6dacaca7559fc5c290cb48" },
  { src = "https://github.com/neovim/nvim-lspconfig", version = "6b6f65de414c5e5962ce4f68e2a73bb4affcf334" },
}

local function setup_plugins()
  require("snacks").setup({ picker = { enabled = true }, bigfile = { enabled = true } })
  map("<leader>ff", function() Snacks.picker.files() end, "Find files")
  map("<leader>fg", function() Snacks.picker.grep() end, "Search project")
  map("<leader>fb", function() Snacks.picker.buffers() end, "Switch buffer")
  require("gitsigns").setup()
  map("<leader>gp", function() require("gitsigns").preview_hunk() end, "Review hunk")
  require("conform").setup({
    formatters_by_ft = {
      javascript = { "prettier" }, typescript = { "prettier" },
      typescriptreact = { "prettier" }, python = { "ruff_format" },
      lua = { "stylua" }, swift = { "swift_format" }, go = { "gofmt" },
    },
  })
  map("<leader>f=", function()
    require("conform").format({ lsp_format = "fallback", timeout_ms = 2500 })
  end, "Format buffer")
  local servers = {
    ts_ls = "typescript-language-server", sourcekit = "sourcekit-lsp",
    pyright = "pyright-langserver", lua_ls = "lua-language-server", gopls = "gopls",
  }
  for server, executable in pairs(servers) do
    if vim.fn.executable(executable) == 1 then vim.lsp.enable(server) end
  end
  vim.api.nvim_create_autocmd("LspAttach", {
    callback = function(event)
      local client = vim.lsp.get_client_by_id(event.data.client_id)
      if client and client:supports_method("textDocument/completion") then
        vim.lsp.completion.enable(true, client.id, event.buf, { autotrigger = true })
      end
    end,
  })
end

vim.api.nvim_create_user_command("WorkPlugins", function()
  if not vim.pack then
    vim.notify("Install Neovim 0.12 or newer for plugins", vim.log.levels.WARN)
    return
  end
  vim.pack.add(specs)
  vim.notify("Restart Neovim to activate installed plugins")
end, {})

if vim.pack then
  local ready = true
  for _, spec in ipairs(specs) do
    local name = spec.src:match("([^/]+)$")
    local path = vim.fn.stdpath("data") .. "/site/pack/core/opt/" .. name
    if vim.fn.isdirectory(path) == 0 then ready = false end
  end
  if ready then
    vim.pack.add(specs)
    setup_plugins()
  end
end

local local_init = vim.fn.stdpath("config") .. "/local.lua"
if vim.fn.filereadable(local_init) == 1 then dofile(local_init) end
