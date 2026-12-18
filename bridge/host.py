"""Cage prompt bridge. Only the host owns this program and the consent UI."""

import json
import os
import re
import stat
import subprocess
import tempfile
import time
from pathlib import Path

base = Path(__file__).resolve().parent
config = json.loads((base / "config.json").read_text())
root = Path(config["queue"])
tools = config["tools"]
allowed = [Path(p) for p in config["roots"]]
os.umask(0o077)
os.chdir(root)
if Path.cwd() != root:
    raise RuntimeError("unexpected queue directory")


def invoke(req):
    name = req["tool"]
    binary = tools[name]
    prompt = req.get("prompt")
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        args = [binary, "--version"]
        if prompt is not None:
            if (
                not isinstance(prompt, str)
                or not prompt.strip()
                or len(prompt.encode()) > 96000
                or "\0" in prompt
            ):
                raise ValueError()
            path = Path(req["cwd"]).resolve()
            if path.is_dir() and any(path == p or p in path.parents for p in allowed):
                cwd = path
            model = req.get("model", "")
            if model and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}", model):
                raise ValueError()
            review = f"{cwd}\n{model}\n\n{prompt}"
            check = subprocess.run(
                [base / "approve", name],
                check=False,
                input=review.encode(),
                timeout=120,
            )
            if check.returncode:
                return [1, "Mac 已拒绝"]
            args = [binary]
            if name == "codex":
                args += [
                    "exec",
                    "--ephemeral",
                    "--skip-git-repo-check",
                    "--sandbox",
                    "read-only",
                    "--ignore-user-config",
                ]
            else:
                args += ["--sandbox", "--mode", "plan", "--disable-slash-commands"]
            if model:
                args += ["--model", model]
            args += ["--print=" + prompt] if name == "agy" else ["-"]
        result = subprocess.run(
            args,
            check=False,
            cwd=cwd,
            input=prompt.encode() if prompt and name == "codex" else b"",
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=480,
        )
        return [
            result.returncode,
            result.stdout[:2000000].decode(errors="replace") or "Mac CLI 未返回正文",
        ]


def process(file):
    fd = os.open(file, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return
        file.unlink()
        if info.st_size > 150000 or abs(time.time() - info.st_mtime) > 180:
            return
        req = json.loads(f.read(150001))
    try:
        reply = invoke(req)
    except (ValueError, TypeError, KeyError, OSError, subprocess.TimeoutExpired) as exc:
        reply = [1, type(exc).__name__]
    with tempfile.NamedTemporaryFile(dir=".", delete=False, mode="w") as out:
        json.dump(reply, out, ensure_ascii=False)
    os.replace(out.name, file.with_suffix(".out"))


for item in list(Path(".").iterdir()):
    try:
        if re.fullmatch(r"[0-9a-f]{32}\.req", item.name):
            process(item)
        elif (
            re.fullmatch(r"[0-9a-f]{32}\.out", item.name)
            and time.time() - item.lstat().st_mtime > 900
        ):
            item.unlink()
    except (OSError, ValueError, RecursionError) as exc:
        print(type(exc).__name__)
