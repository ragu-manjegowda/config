-------------------------------------------------------------------------------
-- Author       : Ragu Manjegowda
-- Github       : @ragu-manjegowda
-------------------------------------------------------------------------------

local vim = vim

local M = {}

local res, utils = pcall(require, "user.utils")
if not res then
    vim.notify("Error loading user.utils", vim.log.levels.ERROR)
    return
end

local lspconfig
res, lspconfig = pcall(require, "lspconfig")
if not res then
    vim.notify("lspconfig not found", vim.log.levels.ERROR)
    return
end

-- Keymap options
-- @param desc string
-- @param bufnr number | nil
-- @return table
local opts = function(desc, bufnr)
    return {
        buffer = bufnr,
        desc = "lsp: " .. desc
    }
end

-- LSP attach keymaps
---@param client vim.lsp.Client
---@param bufnr number
---@return nil
function M.define_lsp_attach_keymap(client, bufnr)
    -- <c-x><c-o> is also mapped to <c-d> in options.lua via wildchar
    vim.opt.omnifunc = "v:lua.vim.lsp.omnifunc"

    if client:supports_method("textDocument/declaration", bufnr) then
        utils.keymap({ "n", "v" }, "<leader>lD",
            "<cmd>lua vim.lsp.buf.declaration()<CR>",
            opts("LSP goto declaration", bufnr))
    end

    if client:supports_method("textDocument/formatting", bufnr) then
        utils.keymap({ "n", "v" }, "<leader>lf",
            "<cmd>lua vim.lsp.buf.format()<CR>",
            opts("LSP formatting", bufnr))
    end
end

vim.api.nvim_create_augroup("lsp attach", { clear = true })
vim.api.nvim_create_autocmd(
    { "LspAttach" },
    {
        group = "lsp attach",
        desc = "LSP on_attach",
        callback = function(args)
            local client = assert(
                vim.lsp.get_client_by_id(args.data.client_id))

            M.define_lsp_attach_keymap(client, args.buf)
        end,
    }
)

-- Setup diagnostics config
---@return nil
function M.setup_diagnostics()
    local signs = {
        Error = "",
        Hint = "",
        Info = "",
        Information = "",
        Warn = ""
    }

    vim.diagnostic.config({
        signs = {
            text = {
                [vim.diagnostic.severity.ERROR] = signs.Error,
                [vim.diagnostic.severity.HINT] = signs.Hint,
                [vim.diagnostic.severity.INFO] = signs.Info,
                [vim.diagnostic.severity.WARN] = signs.Warn
            }
        },
        virtual_lines = {
            current_line = true,
            severity = {
                min = vim.diagnostic.severity.ERROR,
            }
        }
    })

    -- Disable virtual lines by default
    -- Use <leader>ltv to toggle
    vim.diagnostic.config({ virtual_lines = false })

    utils.keymap("n", "<leader>ltv", function()
            local new_config = not vim.diagnostic.config().virtual_lines
            vim.diagnostic.config({ virtual_lines = new_config })
        end,
        opts("Toggle diagnostic virtual_lines"))
end

-- Setup CompletionItemKind
---@return nil
function M.setup_completionKind()
    local protocol
    res, protocol = pcall(require, "vim.lsp.protocol")
    if not res then
        vim.notify("lsp.protocol not found", vim.log.levels.ERROR)
        return
    end

    protocol.CompletionItemKind = {
        "", -- Text
        "", -- Method
        "", -- Function
        "", -- Constructor
        "", -- Field
        "", -- Variable
        "", -- Class
        "ﰮ", -- Interface
        "", -- Module
        "", -- Property
        "", -- Unit
        "", -- Value
        "", -- Enum
        "", -- Keyword
        "﬌", -- Snippet
        "", -- Color
        "", -- File
        "", -- Reference
        "", -- Folder
        "", -- EnumMember
        "", -- Constant
        "", -- Struct
        "", -- Event
        "ﬦ", -- Operator
        "", -- TypeParameter
    }
end

function M.setup_inlayHints()
    vim.lsp.inlay_hint.enable()

    utils.keymap("n", "<leader>lti", function()
            local new_config = not vim.lsp.inlay_hint.is_enabled()
            vim.lsp.inlay_hint.enable(new_config)
        end,
        opts("Toggle inlay hints"))
end

-- Get default config, merge cmp capabilities if available
---@return table
function M.get_default_config()
    local blink_cmp, lsp_defaults

    lsp_defaults = lspconfig.util.default_config

    res, blink_cmp = pcall(require, "blink.cmp")
    if not res then
        vim.notify("blink.cmp not found", vim.log.levels.WARN)
    else
        lsp_defaults.capabilities =
            vim.tbl_deep_extend(
                "force",
                lsp_defaults.capabilities,
                blink_cmp.get_lsp_capabilities({}, false))
    end

    return lsp_defaults
end

-- Get Markdown LSP setup config
---@return table
function M.markdown_setup()
    -- Ensure that dynamicRegistration is enabled!
    -- This allows the LS to take into account actions like the
    -- create Unresolved File code action,
    -- resolving completions for unindexed code blocks, ...
    return {
        capabilities = {
            workspace = {
                didChangeWatchedFiles = {
                    dynamicRegistration = true,
                },
            },
        }
    }
end

-- Get Golang LSP setup config
---@return table
function M.gopls_setup()
    -- Golang
    local cwd = vim.fn.getcwd()

    local bazel_workspace_dir = ""
    local goroot = ""

    if utils.is_bazel_project() then
        goroot = cwd ..
        "/bazel-" .. cwd:match("/([^/]*)$") .. "/external/go_sdk"
        if vim.fn.isdirectory(goroot) ~= 1 then
            goroot = ""
        end

        bazel_workspace_dir = vim.fn.fnamemodify(cwd, ":t")
    end

    return {
        flags = {
            debounce_text_changes = 150,
        },
        settings = {
            gopls = {
                analyses = {
                    unusedparams = true,
                },
                directoryFilters = {
                    "-bazel-bin",
                    "-bazel-out",
                    "-bazel-testlogs",
                    "-bazel-" .. bazel_workspace_dir,
                },
                env = {
                    GOROOT = goroot,
                },
                staticcheck = true
            }
        }
    }
end

-- Get Clangd LSP setup config
---@return table
function M.clangd_setup()
    local clangd_cmd = {
        "clangd",
        "--all-scopes-completion=true",
        "--background-index",
        "--background-index-priority=low",
        "--clang-tidy",
        "--completion-style=detailed",
        "--function-arg-placeholders",
        "--header-insertion=never",
        -- "--include-directory=include/**",
        "-j=4",
        "--pch-storage=memory",
        "--use-dirty-headers",
        -- You MUST set this arg ↓ to your clangd executable location (if not included)!
        -- "--query-driver=/usr/bin/clang++,/usr/bin/**/clang-*,/bin/clang,/bin/clang++,/usr/bin/gcc,/usr/bin/g++",
        -- "--std=c++17",
        -- "--std=c11",
    }

    if vim.uv.os_uname().sysname == "Linux" then
        -- Linux specific exclude this on Mac
        table.insert(clangd_cmd, "--enable-config")
        table.insert(clangd_cmd, "--malloc-trim")
    end

    return {
        root_markers = {
            "compile_commands.json", ".gitignore"
        },
        cmd = clangd_cmd
    }
end

-- Define LSP servers to be setup
---@return table
function M.servers_opts()
    local line_length = 79
    return {
        servers = {
            bashls = {},
            biome = {
                single_file_support = true
            },
            clangd = M.clangd_setup(),
            cmake = {},
            gopls = M.gopls_setup(),
            harper_ls = {
                filetypes = { "html", "toml" },
                settings = {
                    ["harper-ls"] = {
                        linters = {
                            spell_check = false,
                            sentence_capitalization = false,
                        },
                    }
                }
            },
            jsonls = {},
            lua_ls = {
                -- root_dir is .luacheckrc which is added for both awesome and nvim
                settings = {
                    Lua = {
                        completion = {
                            keywordSnippet = "Both",
                            callSnippet = "Both"
                        },
                        format = {
                            defaultConfig = {
                                max_line_length = tostring(line_length)
                            }
                        },
                        hint = { enable = true },
                        telemetry = { enable = false }
                    }
                }
            },
            marksman = M.markdown_setup(),
            pylsp = {
                root_dir = require("user.python-lsp").root_dir,
                cmd = require("user.python-lsp").start,
                flags = {
                    debounce_text_changes = 150
                },
                settings = {
                    pylsp = {
                        plugins = {
                            jedi_completion = {
                                enabled = true,
                                fuzzy = true
                            },
                            pylsp_mypy = { enabled = true },
                            ruff = {
                                enabled = true,
                                lineLength = line_length,
                                extendSelect = { "D", "E", "F", "I" },
                                format = { "I" },
                                pydocstyle = { convention = "google" }
                            },
                            black = {
                                enabled = true,
                                line_length = line_length
                            },
                            pycodestyle = { enabled = false }, -- disable to avoid conflicts
                            autopep8 = { enabled = false },
                            yapf = { enabled = false }
                        },
                        signatures = {
                            formatter = "black",
                            line_length = line_length
                        }
                    }
                }
            },
            ruby_lsp = {
                init_options = {
                    formatter = "none",
                    linters = {}
                }
            },
            rust_analyzer = {
                settings = {
                    ["rust-analyzer"] = {
                        imports = {
                            granularity = {
                                group = "module",
                            },
                            prefix = "self",
                        },
                        cargo = {
                            buildScripts = {
                                enable = true,
                            },
                        },
                        procMacro = {
                            enable = true
                        },
                        inlayHints = {
                            enabled = true,
                            typeHints = {
                                enable = true,
                            },
                        },
                    }
                }
            },
            -- Need this for formatting
            -- https://github.com/standardrb/standard/wiki/IDE:-neovim
            standardrb = {
                single_file_support = true
            },
            starpls = {
                filetypes = { "bzl", "starlark" }
            },
            vimls = {},
            yamlls = {}
        }
    }
end

-- Enable lsp via lspconfig
---@return nil
function M.enable_with_lspconfig()
    vim.lsp.config("*", M.get_default_config())

    local servers_opts = M.servers_opts()
    for server, config in pairs(servers_opts.servers) do
        vim.lsp.config(server, config)
        vim.lsp.enable(server)
        -- lspconfig[server].setup(config)
    end
end

-- Enable lsp via native lsp (not available with lspconfig)
---@return nil
function M.enable_with_vim_lsp()
    local servers = {
        tmuxls = {
            cmd = { "tmux-language-server" },
            filetypes = { "tmux" }
        },
        neomuttls = {
            cmd = { "mutt-language-server" },
            filetypes = { "muttrc", "neomuttrc" }
        }
    }

    for server, config in pairs(servers) do
        vim.lsp.config(server, config)
        vim.lsp.enable(server)
    end
end

function M.config()
    M.setup_completionKind()

    M.enable_with_lspconfig()

    M.enable_with_vim_lsp()

    M.setup_inlayHints()

    M.setup_diagnostics()
end

return M
