"""Pack a ty binary built from this fork as a wheel, using only the standard library.

Usage:
    pack_fork_wheel.py version TAG
    pack_fork_wheel.py pack TAG PLATFORM BINARY OUT_DIR

A tag such as `ty-1.5.0-untyped-call.1` gives the version `1.5.0+untyped.call.1`.
"""

from __future__ import annotations

import base64
import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = "Unofficial build of ty with extra checks for untyped calls and attrs validators."

INIT = "from ty._find_ty import find_ty_bin\n\n__all__ = ['find_ty_bin']\n"
MAIN = '''import os
import subprocess
import sys

from ty import find_ty_bin

if __name__ == "__main__":
    ty = find_ty_bin()
    if sys.platform == "win32":
        sys.exit(subprocess.run([ty, *sys.argv[1:]]).returncode)
    os.execvp(ty, [ty, *sys.argv[1:]])
'''
FIND = '''import os
import sysconfig


def find_ty_bin() -> str:
    """Return the path of the ty binary installed with this package."""
    name = "ty" + (sysconfig.get_config_var("EXE") or "")
    path = os.path.join(sysconfig.get_path("scripts"), name)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    return path
'''


def parse_version(tag: str) -> str:
    match = re.fullmatch(r"ty-(\d+\.\d+\.\d+)-untyped-call\.(\d+)", tag)
    if match is None:
        raise SystemExit(f"unexpected tag: {tag}")
    return f"{match[1]}+untyped.call.{match[2]}"


def pack(tag: str, platform: str, binary: Path, out: Path) -> Path:
    version = parse_version(tag)
    info = f"ty-{version}.dist-info"
    metadata = (
        f"Metadata-Version: 2.4\nName: ty\nVersion: {version}\nSummary: {SUMMARY}\n"
        "License-Expression: MIT\nLicense-File: LICENSE\nRequires-Python: >=3.8\n"
        "Project-URL: Upstream, https://github.com/astral-sh/ty\n"
    )
    wheel = (
        "Wheel-Version: 1.0\nGenerator: pack_fork_wheel\nRoot-Is-Purelib: false\n"
        f"Tag: py3-none-{platform}\n"
    )
    files: list[tuple[str, bytes, int]] = [
        ("ty/__init__.py", INIT.encode(), 0o644),
        ("ty/__main__.py", MAIN.encode(), 0o644),
        ("ty/_find_ty.py", FIND.encode(), 0o644),
        ("ty/py.typed", b"", 0o644),
        (f"ty-{version}.data/scripts/ty", binary.read_bytes(), 0o755),
        (f"{info}/licenses/LICENSE", (ROOT / "LICENSE").read_bytes(), 0o644),
        (f"{info}/METADATA", metadata.encode(), 0o644),
        (f"{info}/WHEEL", wheel.encode(), 0o644),
    ]
    record = ""
    for name, data, _ in files:
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest())
        record += f"{name},sha256={digest.rstrip(b'=').decode()},{len(data)}\n"
    record += f"{info}/RECORD,,\n"
    files.append((f"{info}/RECORD", record.encode(), 0o644))
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"ty-{version}-py3-none-{platform}.whl"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data, mode in files:
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.external_attr = (0o100000 | mode) << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, data)
    return path


if __name__ == "__main__":
    if sys.argv[1:2] == ["version"] and len(sys.argv) == 3:
        print(parse_version(sys.argv[2]))
    elif sys.argv[1:2] == ["pack"] and len(sys.argv) == 6:
        print(pack(sys.argv[2], sys.argv[3], Path(sys.argv[4]), Path(sys.argv[5])))
    else:
        raise SystemExit(__doc__)
