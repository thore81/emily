"""Running version from the .git folder (build time) and tapped words (child page)."""
import json
import zlib
from dataclasses import replace
from pathlib import Path

from emily.parser import wortfrage
from emily.version import lade, lese_version

from .conftest import eltern

C1 = "1" * 40
C2 = "2" * 40
TAG = "3" * 40


def _obj(git: Path, sha: str, data: bytes) -> None:
    p = git / "objects" / sha[:2] / sha[2:]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(zlib.compress(data))


def _git(tmp_path: Path) -> Path:
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "refs" / "tags").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    (git / "refs" / "heads" / "main").write_text(C1 + "\n")
    _obj(git, C1, b"commit 99\x00tree x\ncommitter A <a@example.org> 1796500000 +0100\n\nmsg")
    # annotated tag v0.2.0 -> C1 (loose tag object), lightweight tag old -> C2, packed tag v0.1.0 -> C2
    (git / "refs" / "tags" / "v0.2.0").write_text(TAG + "\n")
    _obj(git, TAG, f"tag 50\x00object {C1}\ntype commit\ntag v0.2.0\n".encode())
    (git / "refs" / "tags" / "old").write_text(C2 + "\n")
    (git / "packed-refs").write_text(f"# pack-refs\n{'4' * 40} refs/tags/v0.1.0\n^{C2}\n")
    return git


def test_version_on_a_branch_with_annotated_tag(tmp_path):
    v = lese_version(_git(tmp_path))
    assert v == {"commit": C1, "kurz": "1111111", "zweig": "main", "tag": "v0.2.0", "datum": "2026-12-05",
                 "seit_tag": None, "abstand": None}


def test_version_detached_on_packed_tag_without_loose_commit(tmp_path):
    git = _git(tmp_path)
    (git / "HEAD").write_text(C2 + "\n")
    v = lese_version(git)
    assert v["zweig"] is None and v["kurz"] == "2222222" and v["tag"] == "v0.1.0" and v["datum"] is None


def test_version_between_releases_names_the_last_tag(tmp_path):
    """A commit after a release shows the release it builds on and the distance, like git describe."""
    git = _git(tmp_path)
    c3, c4 = "5" * 40, "6" * 40
    _obj(git, c3, f"commit 99\x00tree x\nparent {C1}\ncommitter A <a@example.org> 1796600000 +0100\n\nB".encode())
    # a "parent" line in the message must not count
    _obj(git, c4, f"commit 99\x00tree x\nparent {c3}\ncommitter A <a@example.org> 1796700000 +0100\n\n"
                  f"parent {'7' * 40}".encode())
    (git / "refs" / "heads" / "main").write_text(c4 + "\n")
    v = lese_version(git)
    assert v["tag"] is None and v["seit_tag"] == "v0.2.0" and v["abstand"] == 2
    js = (Path(__file__).resolve().parent.parent / "static" / "eltern.js").read_text(encoding="utf-8")
    assert "${v.seit_tag}+${v.abstand}" in js


def test_marker_tags_are_no_versions(tmp_path):
    """Only vX.Y.Z counts: a marker tag such as basis-gespraech-2026-12-07 is neither tag nor seit_tag."""
    git = _git(tmp_path)
    c3 = "5" * 40
    _obj(git, c3, f"commit 99\x00tree x\nparent {C1}\ncommitter A <a@example.org> 1796600000 +0100\n\nB".encode())
    (git / "refs" / "heads" / "main").write_text(c3 + "\n")
    (git / "refs" / "tags" / "basis-gespraech-2026-12-07").write_text(c3 + "\n")
    v = lese_version(git)
    assert v["tag"] is None and v["seit_tag"] == "v0.2.0" and v["abstand"] == 1


def test_no_git_folder(tmp_path):
    assert lese_version(tmp_path / "fehlt") is None
    assert lade(tmp_path / "version.json") is None


def test_overview_shows_version_with_commit_link(env, tmp_path):
    client, _, app = env
    eltern(client)
    assert client.get("/api/eltern/uebersicht").json()["version"] is None  # development build
    datei = tmp_path / "version.json"
    datei.write_text(json.dumps(lese_version(_git(tmp_path))))
    from emily.web.eltern.einstellungen import version_antwort as _version_antwort
    v = _version_antwort(replace(app.state.kontext.settings, version_file=datei, repo_url="https://github.com/example/emily"))
    assert v == {"kurz": "1111111", "zweig": "main", "tag": "v0.2.0", "datum": "2026-12-05",
                 "seit_tag": None, "abstand": None, "url": f"https://github.com/example/emily/commit/{C1}"}


def test_tapped_words_are_word_questions():
    for wort in ("chase", "school trip", "I'm", "don't", "well-known", "Hello"):
        assert wortfrage(f"Was heißt «{wort}»?") == (wort, "en")


def test_child_page_makes_words_tappable():
    js = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    assert "wortTippen" in js and "Was heißt «${wort}»?" in js
    assert "innerHTML" not in js  # still text only


def test_version_after_git_pull_with_packed_objects(tmp_path):
    """After a git pull the commit and the annotated tag object usually arrive in a pack file (NAS)."""
    import shutil
    import subprocess

    import pytest
    if not shutil.which("git"):
        pytest.skip("git not installed")

    def git(cwd, *args):
        return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.org", *args], cwd=cwd,
                              check=True, capture_output=True, text=True).stdout.strip()

    quelle, ziel = tmp_path / "quelle", tmp_path / "ziel"
    quelle.mkdir()
    git(quelle, "init", "-q", "-b", "main")
    for i in range(5):  # similar commits, so the pack also contains deltas
        (quelle / "datei.txt").write_text("Zeile\n" * 200 + f"Änderung {i}\n", encoding="utf-8")
        git(quelle, "add", "-A")
        git(quelle, "commit", "-q", "-m", f"Stand {i}")
    git(quelle, "tag", "-a", "v9.9.9", "-m", "Version")
    ziel.mkdir()
    git(ziel, "init", "-q", "-b", "main")
    git(ziel, "-c", "fetch.unpackLimit=1", "pull", "-q", str(quelle), "main", "--tags")
    assert not any((ziel / ".git" / "objects").glob("??/*")), "objects should only be in the pack"
    v = lese_version(ziel / ".git")
    assert v["commit"] == git(quelle, "rev-parse", "HEAD") and v["zweig"] == "main"
    assert v["tag"] == "v9.9.9" and v["datum"] is not None
