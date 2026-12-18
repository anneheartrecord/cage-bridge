"""Offline tests. No Cage instance, real accounts, network or UI required."""

import json
import os
import subprocess as sp
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

BRIDGE = Path(__file__).resolve().parent


class BridgeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "Mac Home"
        self.home.mkdir()
        self.guest = self.root / "vm"
        self.guest.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            PATH=str(self.root) + os.pathsep + os.environ["PATH"],
            VM=str(self.guest),
        )
        self.script(
            "cage",
            """#!/bin/sh
set -eu
if [ "$1" = agent ]; then
 if [ "$3" = status ]; then
  if read -r unexpected; then exit 3; fi
  echo '{"status":"completed","data":{"ready":true,"project_groups":[]}}'
 else
  cat > "$HOME/request"
  echo '{"status":"completed","data":{}}'
 fi
else
 shift
 export HOME="$VM"
 exec "$@"
fi
""",
        )

    def script(self, name, code):
        file = self.root / name
        file.write_text(code)
        file.chmod(0o700)
        return str(file)

    def cli(self, *args, ok=True):
        r = sp.run(
            [sys.executable, BRIDGE / "cage-bridge", *args],
            check=False,
            env=self.env,
            input="unrelated stdin\n",
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        return r.stdout + r.stderr

    def test_preview_and_missing_mount(self):
        p = self.home / "My Desktop"
        p.mkdir()
        nested = p / "sub"
        nested.mkdir()
        self.assertIn("Share read/write", self.cli("setup", "--preview", p, nested))
        self.assertFalse((self.home / "request").exists())
        self.assertIn("Missing mount", self.cli("setup", p, nested, p, ok=False))
        self.assertEqual(
            json.loads((self.home / "request").read_text())["folders"], [str(p)]
        )
        self.assertFalse((self.guest / p.name).exists())

    def test_paths(self):
        private = self.home / ".private"
        private.mkdir()
        (self.home / "link").symlink_to(private)
        (self.home / "Library").mkdir()
        for bad in (
            self.home,
            self.root,
            private,
            self.home / "link",
            self.home / "Library",
        ):
            self.cli("setup", bad, ok=False)
        self.assertFalse((self.home / "request").exists())

    def test_cookie_pipe(self):
        self.script(
            "auth-vault",
            """#!/bin/sh
case "$1" in
 status) echo "$2: UNKNOWN (exp=-, domain=example.invalid, headers=Cookie)" ;;
 get) echo 'Cookie: demo=fixture' ;;
 set) printf '%s\\n' "$@" > "$HOME/args"; cat > "$HOME/input" ;;
 delete) unlink "$HOME/input" ;;
esac
""",
        )
        msg = self.cli("session", "push", "demo")
        args = (self.guest / "args").read_text()
        self.assertNotIn("fixture", msg + args)
        self.assertIn("bridge-demo", args)
        self.assertIn("example.invalid", args)
        self.assertEqual(
            (self.guest / "input").read_text().strip(), "Cookie: demo=fixture"
        )
        self.cli("session", "delete", "demo")
        self.assertFalse((self.guest / "input").exists())
        for bad in ("0", "-1", "25", "nan"):
            self.cli("session", "push", "demo", "--hours", bad, ok=False)
        self.assertFalse((self.guest / "input").exists())

    def test_expired(self):
        self.script(
            "auth-vault",
            "#!/bin/sh\necho 'demo: EXPIRED (exp=2000-01-01 00:00, domain=example.invalid, headers=Cookie)'\nexit 1\n",
        )
        self.cli("session", "push", "demo", ok=False)
        self.cli("session", "push", "../escape", ok=False)

    def test_gcp_adapter(self):
        self.script("cage-gcp", '#!/bin/sh\necho "helper $1"\n')
        self.assertIn("helper check", self.cli("gcp", "check"))

    def test_broker(self):
        host = self.root / "host.py"
        host.write_bytes((BRIDGE / "host.py").read_bytes())
        queue = self.root / "queue"
        queue.mkdir()
        tool = self.script("codex", '#!/bin/sh\ncat; echo "$@"\n')
        (self.root / "config.json").write_text(
            json.dumps(
                {
                    "queue": str(queue),
                    "tools": {"codex": tool, "agy": tool},
                    "roots": [str(self.home)],
                }
            )
        )

        def send(**req):
            file = queue / (uuid4().hex + ".req")
            file.write_text(json.dumps(dict(cwd=str(self.home), **req)))
            sp.run([sys.executable, "-I", host], env=self.env, check=True)
            self.assertFalse(file.exists())
            return json.loads(file.with_suffix(".out").read_text())

        self.script("approve", "#!/bin/sh\nexit 1\n")
        self.assertNotEqual(send(tool="codex", prompt="example")[0], 0)
        self.assertNotEqual(send(tool="shell", prompt="example")[0], 0)
        self.assertEqual(send(tool="agy", prompt=None)[1], "--version\n")
        self.script("approve", "#!/bin/sh\nexit 0\n")
        msg = send(tool="codex", prompt="sample")[1]
        self.assertIn("sample", msg)
        self.assertIn("--sandbox read-only", msg)
        self.assertIn("--print=--example", send(tool="agy", prompt="--example")[1])
        self.assertNotEqual(send(tool="agy", prompt="x", model="--unsafe")[0], 0)


if __name__ == "__main__":
    unittest.main()
