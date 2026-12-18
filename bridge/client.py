#!/usr/bin/env python3
import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

tool = Path(sys.argv[0]).name.removeprefix("mac-").removeprefix("bridge-")
p = argparse.ArgumentParser()
p.add_argument("--version", action="store_true")
p.add_argument("--model", default="")
p.add_argument("-p", "--print", dest="prompt")
p.add_argument("args", nargs="*")
a = p.parse_args()
if tool == "codex" and a.args[:1] == ["exec"]:
    a.args.pop(0)
prompt = a.prompt or " ".join(a.args)
if not a.version and (not prompt or prompt == "-"):
    if sys.stdin.isatty():
        p.error("请传入提示或通过标准输入提供文本")
    prompt = sys.stdin.read()
root = Path(__file__).resolve().with_name("queue.txt").read_text().strip()
root = Path(root)
q = root / uuid.uuid4().hex
data = json.dumps(
    {
        "tool": tool,
        "prompt": None if a.version else prompt,
        "model": a.model,
        "cwd": os.getcwd(),
    },
    ensure_ascii=False,
)
if len(data.encode()) > 145000 or len(prompt.encode()) > 96000:
    p.error("请求过长")
with q.open("x") as f:
    f.write(data)
req, out = q.with_suffix(".req"), q.with_suffix(".out")
q.rename(req)
if not a.version:
    print("请在 Mac 确认本次调用", file=sys.stderr)
try:
    for i in range(1300):
        if i > 380 and req.exists():
            sys.exit("Mac 服务未接收请求，请检查 LaunchAgent")
        if out.is_file():
            code, result = json.loads(out.read_text())
            print(result.rstrip())
            sys.exit(code)
        time.sleep(0.5)
    sys.exit("Mac 调用超时")
finally:
    req.unlink(missing_ok=True)
    out.unlink(missing_ok=True)
