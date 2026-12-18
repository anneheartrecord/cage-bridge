# Cage Bridge

[简体中文](README.md) · **English** · [Upstream Claude Cage](https://github.com/Lee-xeo/Claude-Cage)

![License](https://img.shields.io/badge/license-MIT-blue) ![Language](https://img.shields.io/badge/language-Python%203.10%2B-3776AB) ![Host](https://img.shields.io/badge/macOS-Debian%20guest-222)

Work on Mac files from a local Claude Cage Debian guest. Share one website session at a time or ask Codex and agy on the Mac to process a prompt. **Changes and deletions inside shared directories affect the originals.**

This independent fork adds [bridge](bridge) to an existing Cage installation. You can keep the original app and VM. Upstream release downloads do not include the bridge.

## Quick start

Install [Claude Cage](https://claude-cage.com/) and initialize its local Debian environment. On macOS you need the Cage CLI, Git and Python 3.10 or later.

```bash
git clone https://github.com/anneheartrecord/cage-bridge.git
cd cage-bridge
./bridge/install
export PATH="$HOME/.local/bin:$PATH"
cage start
mkdir -p "$HOME/Projects"
cage-bridge setup --preview ~/Projects --worktrees
cage-bridge setup ~/Projects --worktrees
cage-bridge doctor
cd ~/Projects && cage claude
```

Add existing folders with `cage-bridge setup ~/Desktop ~/Downloads`. Cage remembers shares. Repeated runs reuse covered paths. Mac absolute paths work in the guest. Existing guest home directories are preserved. The CLI rejects the entire home directory, hidden paths, Library and symlinks. Check private subfolders before sharing a parent. Revoke folder access in the Cage project editor.

Use `/private/tmp/cage-worktrees/` for temporary Git worktrees on Mac storage. Commit changes before the system clears temporary files.

## Selected website sessions

Run the following on the Mac. The vault installer pins [agent-auth-vault](https://github.com/anneheartrecord/agent-auth-vault) and preserves existing commands. Copy request headers from a service you are authorized to use, or skip the import for an existing entry.

```bash
cage-bridge setup --vault
pbpaste | auth-vault import-headers demo --prefer cookie --domain example.com --stdin
cage-bridge session push demo --hours 2
cage-bridge session status demo
```

In the guest, verify the domain and use the corresponding HTTPS endpoint.

```bash
auth-vault status bridge-demo
auth-vault get bridge-demo --curl-config | curl -K - https://example.com/api/me
```

On the Mac, run `cage-bridge session delete demo` to delete the guest copy. The vault defaults to 8 hours, capped at 24 hours or the earlier known expiry. The vault checks expiry locally. Revoke a session at the website to invalidate it. A trusted guest can read all headers in the selected entry and reuse them elsewhere. The domain label is advisory. Browser databases and browser profiles stay untouched.

## Mac tools

Install Swift and sign in to Codex or agy on the Mac. Run `cage-bridge tools install` on the Mac, then try these commands in the guest.

```bash
bridge-codex exec 'Explain how to start this project'
bridge-agy -p 'Summarize the README'
```

Review the tool, directory and prompt on the Mac for each request. Version checks need no approval. Codex uses a read-only sandbox. agy uses plan mode and sandboxing. Unshared working directories fall back to a temporary directory. Reinstall after changing shares. Other guest processes may see prompts and results in the file queue. Approved prompts may reach the model provider. Keep secrets out.

The per-user LaunchAgent preserves existing guest commands. After pending jobs finish, run `cage-bridge tools remove` on the Mac to disable it and remove its guest commands.

## Google Cloud

Run `cage-bridge gcp login` and `cage-bridge gcp check` on the Mac. With Google Cloud CLI installed in the guest, the default flow uses the Mac browser for authorization and updates guest application default credentials. An existing local `cage-gcp` adapter takes precedence and also enables `cage-bridge gcp sync`. Organization-specific credentials and adapters are outside this repository.

## Development

Run `python3 -m unittest discover -s bridge -v`. The installer copies the CLI to `~/.local/share/cage-bridge/bin` and links it from `~/.local/bin`. Repeat installation after updates and reinstall the optional tools service if enabled.
