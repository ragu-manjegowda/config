-------------------------------------------------------------------------------
-- Test user/lspconfig.lua configuration
-- Author       : Ragu Manjegowda
-- Github       : @ragu-manjegowda
-------------------------------------------------------------------------------

local python = require("user.python-lsp")
local join = vim.fs.joinpath

describe("Python analysis paths", function()
    local tmp, project, shared

    local function dir(path)
        vim.fn.mkdir(path, "p")
        return path
    end

    local function interpreter(env)
        dir(join(env, "bin"))
        assert(vim.uv.fs_symlink(vim.v.progpath, join(env, "bin/python")))
        return dir(join(env, "lib/python3.12/site-packages"))
    end

    before_each(function()
        tmp = vim.fn.tempname()
        project = dir(join(tmp, "project"))
        shared = join(tmp, "shared")
        dir(join(project, ".git"))
    end)

    after_each(function()
        vim.fn.delete(tmp, "rf")
    end)

    it("prefers the project venv and keeps the shared packages as a fallback", function()
        local shared_site = interpreter(shared)
        local env = join(project, ".venv")
        interpreter(env)
        local paths = python.resolve(dir(join(project, "src")), shared)
        assert.equals(join(env, "bin/python"), paths.python)
        assert.same({ shared_site }, paths.fallbacks)
        assert.same({}, paths.sources)
    end)

    it("falls back without crossing repo boundaries or following broken executables", function()
        interpreter(join(tmp, ".venv"))
        dir(join(project, ".venv/bin"))
        assert(vim.uv.fs_symlink(join(tmp, "gone"), join(project, ".venv/bin/python")))
        assert.is_nil(python.resolve(project, shared).python)
        interpreter(shared)
        assert.equals(join(shared, "bin/python"), python.resolve(project, shared).python)
    end)

    it("uses the nearest project's declared import names without copying source files", function()
        local source = dir(join(project, "src/ui"))
        local app = join(source, "app.py")
        vim.fn.writefile({ "class AndroidTVRemoteApp: pass" }, app)
        local generated = dir(join(project, "generated modules"))
        vim.fn.writefile({
            "[tool.setuptools.package-dir]", 'android_tv_remote = "src"', '"" = "generated modules"',
            'not_built = "missing"',
        }, join(project, "pyproject.toml"))
        local paths = python.resolve(dir(join(project, "tests")), shared)
        assert.equals(2, #paths.mypy_sources)
        local aliases = paths.mypy_sources[1]
        assert.equals(app, vim.uv.fs_realpath(join(aliases, "android_tv_remote/ui/app.py")))
        assert.is_nil(vim.uv.fs_lstat(join(aliases, "not_built")))
        assert.equals(generated, paths.mypy_sources[2])
        assert.same({}, paths.sources)
        assert.is_nil(vim.uv.fs_lstat(join(project, "android_tv_remote")))

        local nested = dir(join(project, "nested"))
        vim.fn.writefile({ "[project]", 'name = "other"' }, join(nested, "pyproject.toml"))
        assert.same({}, python.resolve(nested, shared).mypy_sources)
    end)

    it("passes generated roots to both analyzers but keeps temporary aliases out of Jedi", function()
        dir(join(project, "src"))
        vim.fn.writefile({ "[tool.setuptools]", 'package-dir = {demo = "src"}' }, join(project, "pyproject.toml"))
        local config = {
            root_dir = project,
            settings = { pylsp = { plugins = { pylsp_mypy = {} } } },
            cmd_env = { MYPYPATH = "build/generated" },
        }
        local rpc_start = require("luassert.stub").new(vim.lsp.rpc, "start", function(_, _, opts)
            return opts.env
        end)
        local ok, env = pcall(python.start, {}, config)
        rpc_start:revert()
        assert.is_true(ok, tostring(env))
        local sources = vim.split(env.MYPYPATH, ":", { plain = true })
        assert.equals(join(project, "src"), vim.uv.fs_realpath(join(sources[1], "demo")))
        assert.equals(join(project, "build/generated"), sources[2])
        local jedi = config.settings.pylsp.plugins.jedi.extra_paths
        assert.is_true(vim.tbl_contains(jedi, join(project, "build/generated")))
        assert.is_false(vim.tbl_contains(jedi, sources[1]))
    end)

    it("uses the buffer's Bazel package, not the editor cwd or a sibling target", function()
        vim.fn.writefile({}, join(project, "MODULE.bazel"))
        local package = dir(join(project, "apps/demo"))
        vim.fn.writefile({}, join(package, "BUILD.bazel"))
        local src = dir(join(package, "src"))
        local bufnr = vim.fn.bufadd(join(src, "main.py"))
        local root
        python.root_dir(bufnr, function(path) root = path end)
        assert.equals(package, root)
        local output = dir(join(project, "bazel-out/fastbuild/bin"))
        assert(vim.uv.fs_symlink(output, join(project, "bazel-bin")))
        local bin = join(project, "bazel-bin")
        local target = join(bin, "apps/demo/tool.runfiles")
        local wheel = dir(join(target, "_main/3rdparty/bazel/pip/sample/lib"))
        local site = dir(join(target, "pip+numpy/site-packages"))
        local other = dir(join(bin, "apps/other/test.runfiles/pip+other/site-packages"))
        dir(join(project, "bazel-out/stale/bin"))
        local shared_site = interpreter(shared)
        interpreter(join(project, ".venv"))
        local paths = python.resolve(root, shared)
        assert.equals(shared_site, paths.fallbacks[1])
        assert.is_true(vim.tbl_contains(paths.fallbacks, site))
        assert.is_true(vim.tbl_contains(paths.fallbacks, wheel))
        assert.is_false(vim.tbl_contains(paths.fallbacks, other))
        assert.same({ project, bin, target }, paths.sources)
    end)

    it("uses a built environment when neither regular venv is available", function()
        vim.fn.writefile({}, join(project, "WORKSPACE"))
        local bin = dir(join(project, "bazel-out/debug/bin"))
        local env = join(bin, "tool.venv")
        interpreter(env)
        local wheel = dir(join(bin, "3rdparty/bazel/pip/sample/lib"))
        local paths = python.resolve(project, shared)
        assert.equals(join(env, "bin/python"), vim.fs.normalize(paths.python))
        assert.same({ wheel }, paths.fallbacks)
    end)
end)
