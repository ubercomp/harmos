"""Reference material by URL and hash, so the bundle cites nothing it cannot obtain.

The files are someone else's copyright and are not in the repository. The sources file
records where each came from and what it hashed to, which makes a citation checkable
rather than a claim about one machine's filesystem, and an entry no document cites is
reported, because a source that carries no argument is budget.
"""

from __future__ import annotations

import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .config import SOURCES
from .report import Finding, Result
from .source import Blob, Kind

PURPOSE = (
    "a citation that points at one machine's filesystem cannot be checked by anyone "
    "else, and a hash says the file is the one the argument was built on"
)

STORE = Path("docs/sources")
AGENT = "harmos/0.1 (reference fetcher)"


@dataclass
class Source:
    id: str
    title: str
    file: str
    url: str = ""
    sha256: str = ""
    authors: str = ""
    cite: str = ""
    note: str = ""


def load(root: Path) -> list[Source]:
    path = root / SOURCES
    if not path.is_file():
        return []
    raw = tomllib.loads(path.read_text())
    return [Source(**entry) for entry in raw.get("source", [])]


def digest(path: Path) -> str:
    out = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            out.update(chunk)
    return out.hexdigest()


def fetch(source: Source, target: Path) -> str:
    request = urllib.request.Request(source.url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        body = response.read()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    return sha256(body).hexdigest()


def inspect(root: Path, source: Source) -> tuple[str, str]:
    target = root / STORE / source.file
    if target.is_file():
        if not source.sha256:
            return "present", "no hash recorded, not verified"
        actual = digest(target)
        if actual == source.sha256:
            return "ok", "verified"
        return "mismatch", f"hashed {actual[:16]}, manifest says {source.sha256[:16]}"
    if not source.url:
        return "manual", "no url; obtain a copy and put it in place"
    return "missing", "not fetched"


def run(cfg, blobs: list[Blob], download: bool = False) -> Result:
    manifest = load(cfg.root)
    prose = [b.data.decode("utf-8", "replace") for b in blobs if b.kind is Kind.DOC]
    if not manifest:
        return Result(
            name="sources",
            purpose=PURPOSE,
            ok=True,
            headline="no manifest",
        )

    findings: list[Finding] = []
    counts = {"ok": 0, "missing": 0, "manual": 0, "mismatch": 0, "present": 0, "uncited": 0}

    for source in manifest:
        if not any(f"`{source.id}`" in text for text in prose):
            counts["uncited"] += 1
            findings.append(Finding(where=source.id, what="no document cites it", kind="uncited"))
        state, detail = inspect(cfg.root, source)

        if download and state == "missing":
            target = cfg.root / STORE / source.file
            try:
                got = fetch(source, target)
            except (urllib.error.URLError, OSError) as exc:
                state, detail = "mismatch", f"fetch failed: {exc}"
            else:
                if source.sha256 and got != source.sha256:
                    state = "mismatch"
                    detail = f"fetched {got[:16]}, manifest says {source.sha256[:16]}"
                else:
                    state, detail = "ok", "fetched and verified"

        counts[state] = counts.get(state, 0) + 1
        if state in {"mismatch", "manual", "missing"}:
            findings.append(Finding(where=source.id, what=detail, kind=state))

    ok = counts["mismatch"] == 0
    return Result(
        name="sources",
        purpose=PURPOSE,
        ok=ok,
        headline=f"{counts['ok']} verified, {len(findings)} need attention",
        findings=findings,
        table=[(state, str(count)) for state, count in counts.items() if count],
        advice="run `harmos sources --fetch` to download what is missing",
    )
