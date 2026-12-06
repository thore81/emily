"""Which version is running: commit, branch, tag and date, read from the .git folder at build time.

The Docker build gets the repository's .git folder as an extra, read-only build context (docker-compose.yml,
additional_contexts) and runs ``python -m emily.version /git /app/version.json``. No git program is needed.
At runtime the app only reads version.json, so the parents' area shows the code that is really running,
also after a ``git pull`` without a rebuild.
"""
from __future__ import annotations

import json
import re
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path

_SHA = re.compile(r"^[0-9a-f]{40}$")


def _read(p: Path) -> str | None:
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _refs(git: Path) -> dict[str, str]:
    """All refs (name -> sha) from loose ref files and packed-refs; peeled tags as name^{} -> commit."""
    refs: dict[str, str] = {}
    packed = _read(git / "packed-refs") or ""
    last = None
    for line in packed.splitlines():
        if line.startswith("^") and last and _SHA.match(line[1:]):
            refs[last + "^{}"] = line[1:]
        elif " " in line and not line.startswith("#"):
            sha, name = line.split(" ", 1)
            if _SHA.match(sha):
                refs[name] = sha
                last = name
    base = git / "refs"
    if base.is_dir():
        for f in base.rglob("*"):
            sha = _read(f) if f.is_file() else None
            if sha and _SHA.match(sha):
                refs["refs/" + f.relative_to(base).as_posix()] = sha
    return refs


def _object(git: Path, sha: str) -> bytes | None:
    """A loose object (decompressed), None if it is packed or missing."""
    try:
        return zlib.decompress((git / "objects" / sha[:2] / sha[2:]).read_bytes())
    except (OSError, zlib.error):
        return None


def _tag_target(git: Path, sha: str) -> str:
    """For an annotated tag object the commit it points to; otherwise the sha itself."""
    obj = _object(git, sha)
    if obj and obj.startswith(b"tag "):
        body = obj.split(b"\x00", 1)[-1]  # after the "tag <size>" header
        m = re.search(rb"^object ([0-9a-f]{40})$", body, re.MULTILINE)
        if m:
            return m.group(1).decode()
    return sha


def _commit_date(git: Path, sha: str) -> str | None:
    obj = _object(git, sha)
    m = re.search(rb"^committer .* (\d+) [+-]\d{4}$", obj or b"", re.MULTILINE)
    return datetime.fromtimestamp(int(m.group(1)), timezone.utc).date().isoformat() if m else None


def lese_version(git: Path) -> dict | None:
    """{"commit", "kurz", "zweig", "tag", "datum"} from a .git folder, or None without one."""
    head = _read(git / "HEAD")
    if not head:
        return None
    refs = _refs(git)
    zweig = None
    if head.startswith("ref: "):
        name = head[5:].strip()
        zweig = name.removeprefix("refs/heads/")
        sha = refs.get(name)
    else:
        sha = head
    if not sha or not _SHA.match(sha):
        return None
    tags = sorted(
        name.removeprefix("refs/tags/") for name, ziel in refs.items()
        if name.startswith("refs/tags/") and not name.endswith("^{}")
        and (refs.get(name + "^{}") or _tag_target(git, ziel)) == sha
    )
    return {"commit": sha, "kurz": sha[:7], "zweig": zweig, "tag": tags[-1] if tags else None,
            "datum": _commit_date(git, sha)}


def lade(pfad: Path) -> dict | None:
    """The version file written at build time (None in development and tests)."""
    try:
        data = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("kurz"), str) else None


if __name__ == "__main__":  # python -m emily.version <git folder> <output file>
    version = lese_version(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(version), encoding="utf-8")
    print("version:", version)
