describe("Yank and filetype autocommands", function()
    local deprecate = vim.deprecate

    before_each(function()
        require("user.autocommands").set_autocommands_using_lua()
        vim.cmd("enew!")
    end)

    after_each(function()
        vim.deprecate = deprecate
    end)

    it("highlights a real yank without a deprecation warning", function()
        local warnings = {}
        vim.deprecate = function(name) table.insert(warnings, name) end
        vim.api.nvim_buf_set_lines(0, 0, -1, false, { "fixture" })
        vim.cmd("normal! yy")
        local marks = vim.api.nvim_buf_get_extmarks(0, -1, 0, -1,
            { details = true })
        assert.is_true(vim.iter(marks):any(function(mark)
            return mark[4].hl_group == "IncSearch"
        end))
        assert.same({}, warnings)
    end)

    it("keeps help mappings out of ordinary buffers", function()
        vim.api.nvim_exec_autocmds("FileType",
            { pattern = "help", group = "manpage_keymaps" })
        local mapping = vim.fn.maparg("<CR>", "n", false, true)
        assert.equals(1, mapping.buffer)
        assert.equals("K", mapping.rhs)
        vim.cmd("enew!")
        assert.not_equals("Go to section",
            vim.fn.maparg("<CR>", "n", false, true).desc)
    end)
end)
