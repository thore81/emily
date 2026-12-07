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
_VERSION = re.compile(r"^v\d+\.\d+\.\d+$")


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


_PACK_TYPEN = {1: b"commit", 2: b"tree", 3: b"blob", 4: b"tag"}


def _pack_offset(idx: bytes, sha: str) -> int | None:
    """Offset of an object in a pack, from its version 2 index file (.idx)."""
    if idx[:8] != b"\xfftOc\x00\x00\x00\x02":
        return None
    roh = bytes.fromhex(sha)
    fanout = [int.from_bytes(idx[8 + 4 * i:12 + 4 * i], "big") for i in range(256)]
    n = fanout[255]
    lo, hi = (fanout[roh[0] - 1] if roh[0] else 0), fanout[roh[0]]
    namen = 8 + 1024
    while lo < hi:  # binary search in the sorted object names
        mitte = (lo + hi) // 2
        name = idx[namen + 20 * mitte:namen + 20 * mitte + 20]
        if name == roh:
            pos = namen + 24 * n + 4 * mitte  # after the names and the CRC table
            off = int.from_bytes(idx[pos:pos + 4], "big")
            if off & 0x80000000:  # large offset table
                gross = namen + 28 * n + 8 * (off & 0x7FFFFFFF)
                off = int.from_bytes(idx[gross:gross + 8], "big")
            return off
        if name < roh:
            lo = mitte + 1
        else:
            hi = mitte
    return None


def _delta(basis: bytes, delta: bytes) -> bytes:
    """Apply a git delta to its base object."""
    pos = 0
    for _ in range(2):  # source and target size (varints), not needed
        while delta[pos] & 0x80:
            pos += 1
        pos += 1
    out = bytearray()
    while pos < len(delta):
        op = delta[pos]
        pos += 1
        if op & 0x80:  # copy from the base
            off = size = 0
            for i in range(4):
                if op & (1 << i):
                    off |= delta[pos] << (8 * i)
                    pos += 1
            for i in range(3):
                if op & (1 << (4 + i)):
                    size |= delta[pos] << (8 * i)
                    pos += 1
            out += basis[off:off + (size or 0x10000)]
        elif op:  # insert new bytes
            out += delta[pos:pos + op]
            pos += op
    return bytes(out)


def _pack_objekt(git: Path, pack: bytes, off: int, tiefe: int = 0) -> tuple[bytes, bytes] | None:
    """(type, content) of the object at offset off in a pack; deltas are resolved."""
    if tiefe > 50:
        return None
    b = pack[off]
    typ, pos = (b >> 4) & 7, off + 1
    while b & 0x80:  # size varint, not needed: zlib knows where the data ends
        b = pack[pos]
        pos += 1
    if typ == 6:  # delta against an object earlier in the same pack
        b = pack[pos]
        pos += 1
        rueck = b & 0x7F
        while b & 0x80:
            b = pack[pos]
            pos += 1
            rueck = ((rueck + 1) << 7) | (b & 0x7F)
        basis = _pack_objekt(git, pack, off - rueck, tiefe + 1)
    elif typ == 7:  # delta against an object named by its sha
        basis = _objekt_mit_typ(git, pack[pos:pos + 20].hex(), tiefe + 1)
        pos += 20
    elif typ in _PACK_TYPEN:
        return _PACK_TYPEN[typ], zlib.decompressobj().decompress(pack[pos:])
    else:
        return None
    if basis is None:
        return None
    return basis[0], _delta(basis[1], zlib.decompressobj().decompress(pack[pos:]))


def _objekt_mit_typ(git: Path, sha: str, tiefe: int = 0) -> tuple[bytes, bytes] | None:
    """(type, content) of an object, loose or in a pack file (after a git pull objects are usually packed)."""
    try:
        roh = zlib.decompress((git / "objects" / sha[:2] / sha[2:]).read_bytes())
        kopf, _, inhalt = roh.partition(b"\x00")
        return kopf.split(b" ")[0], inhalt
    except (OSError, zlib.error):
        pass
    pack_dir = git / "objects" / "pack"
    for idx_datei in sorted(pack_dir.glob("*.idx")) if pack_dir.is_dir() else []:
        try:
            off = _pack_offset(idx_datei.read_bytes(), sha)
            if off is not None:
                return _pack_objekt(git, idx_datei.with_suffix(".pack").read_bytes(), off, tiefe)
        except (OSError, zlib.error, IndexError, ValueError):
            return None
    return None


def _object(git: Path, sha: str) -> bytes | None:
    """An object with its "type size" header, as a loose object stores it; None if missing."""
    o = _objekt_mit_typ(git, sha)
    return o[0] + b" " + str(len(o[1])).encode() + b"\x00" + o[1] if o else None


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


def _parents(git: Path, sha: str) -> list[str]:
    obj = _object(git, sha)
    kopf = (obj or b"").split(b"\x00", 1)[-1].split(b"\n\n", 1)[0]
    return [m.decode() for m in re.findall(rb"^parent ([0-9a-f]{40})$", kopf, re.MULTILINE)]


def _letzter_tag(git: Path, sha: str, tag_von: dict[str, list[str]], grenze: int = 5000) -> tuple[str, int] | None:
    """The nearest tag in the history before sha and how many commits lie in between (like git describe)."""
    stufe, gesehen = [sha], {sha}
    for abstand in range(1, grenze):
        naechste = []
        for c in stufe:
            for p in _parents(git, c):
                if p not in gesehen:
                    gesehen.add(p)
                    naechste.append(p)
        if not naechste:
            return None
        treffer = sorted(t for c in naechste for t in tag_von.get(c, []))
        if treffer:
            return treffer[-1], abstand
        stufe = naechste
    return None


def lese_version(git: Path) -> dict | None:
    """{"commit", "kurz", "zweig", "tag", "datum", "seit_tag", "abstand"} from a .git folder, or None without one.

    tag is set only if the commit itself is tagged; otherwise seit_tag/abstand name the last tag before it
    (shown as v0.4.0+1), so a build between two releases still shows which release it builds on.
    """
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
    tag_von: dict[str, list[str]] = {}
    for name, ziel in refs.items():
        # Only release tags (vX.Y.Z); markers such as basis-gespraech-2026-12-07 are no versions.
        if name.startswith("refs/tags/") and not name.endswith("^{}") and _VERSION.match(name[10:]):
            commit = refs.get(name + "^{}") or _tag_target(git, ziel)
            tag_von.setdefault(commit, []).append(name.removeprefix("refs/tags/"))
    tags = sorted(tag_von.get(sha, []))
    vorher = None if tags else _letzter_tag(git, sha, tag_von)
    return {"commit": sha, "kurz": sha[:7], "zweig": zweig, "tag": tags[-1] if tags else None,
            "datum": _commit_date(git, sha), "seit_tag": vorher[0] if vorher else None,
            "abstand": vorher[1] if vorher else None}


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
