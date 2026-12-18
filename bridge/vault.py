"""Install only the upstream auth-vault CLI code on both sides."""

import shutil
import subprocess as sp
import tempfile
import zipapp
from pathlib import Path

SOURCE = "https://github.com/anneheartrecord/agent-auth-vault.git"
REVISION = "7417ccf148309864ca6afe6b6c9ce355832a315b"


def build(root):
    source = root / "source"
    sp.run(["git", "init", "-q", source], check=True)
    sp.run(
        ["git", "-C", source, "fetch", "-q", "--depth=1", SOURCE, REVISION], check=True
    )
    sp.run(
        ["git", "-C", source, "checkout", "-q", REVISION, "--", "src/auth_vault"],
        check=True,
    )
    archive = root / "auth-vault"
    zipapp.create_archive(
        source / "src",
        archive,
        interpreter="/usr/bin/env python3",
        main="auth_vault.cli:main",
    )
    archive.chmod(0o700)
    sp.run([archive, "--version"], check=True)
    return archive


def install():
    with tempfile.TemporaryDirectory() as tmp:
        archive = build(Path(tmp))
        target = Path.home() / ".local/bin/auth-vault"
        target.parent.mkdir(exist_ok=True, parents=True)
        if (
            not shutil.which("auth-vault")
            and not target.is_symlink()
            and not target.exists()
        ):
            with target.open("xb") as f:
                f.write(archive.read_bytes())
            target.chmod(0o700)
        sp.run(
            [
                "cage",
                "run",
                "sh",
                "-ec",
                """
            if command -v auth-vault >/dev/null; then
                cat >/dev/null
            else
                umask 077
                mkdir -p "$HOME/.local/bin"
                set -C
                cat > "$HOME/.local/bin/auth-vault"
                chmod 700 "$HOME/.local/bin/auth-vault"
            fi
            auth-vault --version
        """,
            ],
            input=archive.read_bytes(),
            check=True,
        )


if __name__ == "__main__":
    install()
