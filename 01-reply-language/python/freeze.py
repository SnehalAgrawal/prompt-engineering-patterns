"""
Freezes the protocol, the inputs and the code that decides a result, by SHA-256.

    python freeze.py                  # writes data/FROZEN.json (done once, before the first reported run)
    python freeze.py --addendum 1     # writes data/FROZEN-2.json after PROTOCOL-ADDENDUM-1.md (before d1)
    python freeze.py --check          # exits with an error if any file in the latest freeze changed

run.py refuses a reported run when the check fails. PROTOCOL.md was hashed on its own before the
dev run (data/PROTOCOL.sha256), and the full freeze came after the dev run, before any reported run.
Addendum N was hashed on its own before its code changes, and freeze N+1 came before its first run.
"""

import datetime
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "data" / "FROZEN.json"

FILES = [
    "PROTOCOL.md",
    "data/cases.json",
    "data/help_center.json",
    "data/detector_heldout.json",
    "python/detect.py",
    "python/prompts.py",
    "python/run.py",
    "python/judge.py",
    "python/labels.py",
    "python/report.py",
]


def latest_freeze() -> Path:
    numbered = sorted(ROOT.glob("data/FROZEN-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    return numbered[-1] if numbered else FROZEN


def sha256(path: str) -> str:
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def check_frozen() -> None:
    latest = latest_freeze()
    if not latest.exists():
        sys.exit("data/FROZEN.json is missing: freeze before a reported run.")
    frozen = json.loads(latest.read_text())["sha256"]
    changed = [path for path, digest in frozen.items() if sha256(path) != digest]
    if changed:
        sys.exit(f"Frozen files changed: {', '.join(changed)}")


def main() -> None:
    if "--check" in sys.argv:
        check_frozen()
        print(f"Freeze holds: every frozen file matches data/{latest_freeze().name}.")
        return
    files, target = FILES, FROZEN
    if "--addendum" in sys.argv:
        n = int(sys.argv[sys.argv.index("--addendum") + 1])
        files = FILES + [f"PROTOCOL-ADDENDUM-{k}.md" for k in range(1, n + 1)]
        target = ROOT / "data" / f"FROZEN-{n + 1}.json"
    if target.exists():
        sys.exit(f"{target.name} exists. A new freeze needs a protocol addendum first.")
    target.write_text(json.dumps({
        "frozen_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha256": {path: sha256(path) for path in files},
    }, indent=1) + "\n")
    print(target.read_text())


if __name__ == "__main__":
    main()
