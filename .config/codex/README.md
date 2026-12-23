# Codex launcher and Solarized themes

`~/.local/bin/cx` provides session picking, a Git-root workspace sandbox, and
Solarized themes for the Codex CLI.

```sh
cx                         # normal Codex, normal approval settings
cx --inference             # NVIDIA inference instead of ChatGPT for this launch
cx --inference --vpn       # same endpoint through the isolated Prisma VPN
cx --session               # fzf picker; Enter resumes, Ctrl-D twice deletes
cx --session UUID          # resume a specific session
cx --session --vpn         # resume Codex through the isolated Prisma Access VPN
cx --sandbox               # run from the root of a Git checkout
cx --sandbox --session     # resume in the current Git checkout with workspace permissions
cx --search -m MODEL       # ordinary Codex options are forwarded
cx -- exec --help          # -- stops interpreting launcher options
```

The picker reads only thread metadata from Codex's SQLite state. It excludes
archived and subagent threads; deletion uses `codex delete --force`. Cancelling
the picker does not start Codex. `--session=UUID` also works.
Use `cx --session` for chats on the provider in `config.toml` and
`cx --inference --session` for NVIDIA chats. Codex binds a saved chat to its
original provider. Changing the profile cannot move the chat to another provider.

Local interactive `cx` launches use the shared daemon. When the client exits,
`cx` asks Codex to stop the daemon only if the local socket has no other
clients and the server reports no active turns or queued work. Remote-control
daemons and inconclusive checks are left alone. This best-effort cleanup uses
Linux `ss` and Python `websockets`.

`--inference` selects `$CODEX_HOME/inference.config.toml` and the NVIDIA model
catalog. Export `OPENCODE_API_KEY` in the launching shell. Inference sessions
use a separate process, not the shared daemon, and do not replace your ChatGPT
login. Start plain `cx` to use your normal provider again.

## Isolated VPN

`--vpn` routes Codex and OpenCode HTTP and HTTPS requests through the same Prisma
Access namespace TCP helper used by SSH. A connected isolated tunnel is reused.
If needed, Prisma Access starts it with the normal gateway picker. The launch
requires the installed Prisma Access package's existing passwordless TCP-helper
permission and system Python 3. Each launcher loads `prisma_vpn.py` from its own
XDG config directory. The OpenCode entry point loads the shared proxy from the
Codex config directory. Codex runs without the shared daemon so resumed sessions
use the proxy. Local loopback requests stay direct.

## Sandbox

Run `cx --sandbox` from the root of a Git checkout. It starts a local Codex
process with `--sandbox workspace-write --ask-for-approval on-request --no-daemon`.
Codex can run routine workspace commands directly when permitted by the active
policy. Network access and actions outside the workspace may require approval.

When resuming a session with `--sandbox --session`, the current checkout is used
as the working directory. To select a different native mode, pass `-s MODE` or
`--sandbox=MODE` in a plain `cx` invocation.

## Themes and darkman

`themes/solarized-opencode-{dark,light}.tmTheme` uses the palette and syntax/diff
colors from `~/.config/opencode/themes/solarized-{dark,light}.json`. Distinct names
avoid colliding with Codex's built-in Solarized themes. Codex uses terminal
defaults for the editable prompt and popup surfaces. In tmux, `cx` temporarily
sets its own pane's default foreground/background to the selected Solarized
colors, including when tmux has cached an old light palette. Previous pane
overrides (or inheritance) are restored on exit. Outside tmux, these surfaces
follow the terminal theme; Alacritty already switches Solarized through darkman.
Codex derives its own panel shading from that background.

The darkman hooks update `[tui].theme` in `config.toml`, and `cx` synchronizes it
with `darkman get` before launch. A running Codex session needs `/theme` or a
restart to select the new custom theme; the hooks do not provide live reload.
Themes selected outside this managed pair are preserved. Updates retain
unrelated settings, comments, and file permissions, and reject invalid TOML.

`CODEX_HOME` defaults to `$XDG_CONFIG_HOME/codex` (normally `~/.config/codex`),
matching the installed `codex` wrapper. A custom `CODEX_HOME` receives missing
theme files. Runtime data and credentials are ignored by this directory's
allowlist `.gitignore`.

Dependencies: installed Codex, Bash, the shared
`~/.local/share/venv/bin/python` (Python 3.11+), fzf for the picker, and
Git for the workspace sandbox. `CX_PYTHON` overrides the helper interpreter.

## Checks

```sh
~/.local/share/venv/bin/python -m unittest discover -s ~/.config/codex/tests -v
ruff check ~/.config/codex
bash -n ~/.local/bin/cx
```

The regression suite isolates user state and mocks interactive tools. A native
Codex sandbox check can verify CLI compatibility and workspace access.
