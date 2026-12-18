"""Install a private, user-scoped, two-command prompt broker."""

import json
import os
import plistlib
import shutil
import subprocess as sp
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
home = Path.home()
label = "local.cage-bridge.prompts"
domain = f"gui/{os.getuid()}"
plist = home / "Library/LaunchAgents" / (label + ".plist")
base = home / ".local/share/cage-bridge/prompts"
client = r"""
import os,sys
from pathlib import Path
home=Path.home()
base=home/'.local/share/cage-bridge'
bin=home/'.local/bin'
script=base/'client.py'
aliases=['bridge-agy','bridge-codex','mac-agy','mac-codex','agy']
if sys.argv[1]=='remove':
    for name in aliases:
        link=bin/name
        if link.is_symlink() and link.readlink()==script:
            link.unlink()
    for path in [script,base/'queue.txt']:
        path.unlink(missing_ok=True)
else:
    base.mkdir(parents=True,exist_ok=True)
    bin.mkdir(parents=True,exist_ok=True)
    for path,content in [(script,sys.stdin.buffer.read()),(base/'queue.txt',sys.argv[2].encode())]:
        if path.is_symlink(): sys.exit('Unexpected symlink')
        path.write_bytes(content)
        path.chmod(0o700 if path==script else 0o600)
    for name in aliases:
        link=bin/name
        if not os.path.lexists(link):
            link.symlink_to(script)
        elif not link.is_symlink() or link.readlink()!=script:
            print('Kept existing command:',name)
"""


def stop():
    if (
        sp.run(
            ["launchctl", "print", f"{domain}/{label}"],
            check=False,
            capture_output=True,
        ).returncode
        == 0
    ):
        sp.run(["launchctl", "bootout", f"{domain}/{label}"], check=True)
    plist.unlink(missing_ok=True)


def main(action, shared, *roots):
    os.umask(0o077)
    if action == "remove":
        stop()
        sp.run(["cage", "run", "python3", "-c", client, "remove"], check=True)
        for name in ("approve", "host.py", "config.json"):
            (base / name).unlink(missing_ok=True)
        return
    queue = Path(shared) / "cage-bridge-prompts"
    if not queue.is_absolute() or queue.resolve() != queue or not queue.parent.is_dir():
        sys.exit("Unexpected Cage downloads path")
    for target in [base, plist, here]:
        if target.resolve() != target or any(target.is_relative_to(r) for r in roots):
            sys.exit("Install outside guest-writable roots with bridge/install first")
    tools = {
        name: shutil.which(name) for name in ("codex", "agy") if shutil.which(name)
    }
    if not tools or any(
        not Path(p).is_absolute()
        or any(Path(p).resolve().is_relative_to(r) for r in roots)
        for p in tools.values()
    ):
        sys.exit("Install Codex or agy outside shared directories")
    base.mkdir(parents=True, exist_ok=True)
    queue.mkdir(exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    sp.run(["swiftc", here / "approve.swift", "-o", base / "approve.new"], check=True)
    stop()
    (base / "approve.new").replace(base / "approve")
    shutil.copyfile(here / "host.py", base / "host.py")
    (base / "config.json").write_text(
        json.dumps({"queue": str(queue), "tools": tools, "roots": roots})
    )
    with plist.open("wb") as f:
        plistlib.dump(
            {
                "Label": label,
                "ProgramArguments": [sys.executable, "-I", str(base / "host.py")],
                "EnvironmentVariables": {
                    "PATH": f"{home}/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
                },
                "WatchPaths": [str(queue)],
                "StartInterval": 15,
                "ThrottleInterval": 2,
                "RunAtLoad": True,
            },
            f,
        )
    sp.run(["launchctl", "bootstrap", domain, plist], check=True)
    sp.run(
        ["cage", "run", "python3", "-c", client, "install", queue],
        input=(here / "client.py").read_bytes(),
        check=True,
    )
    print("Installed:", ", ".join("bridge-" + t for t in tools))


if __name__ == "__main__":
    main(*sys.argv[1:])
