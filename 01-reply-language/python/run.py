"""
Runs every case through every design once, with one seed, and saves every reply.

    python run.py --run r1 --seed 1            # a reported run (refuses unless the freeze holds)
    python run.py --run r1check --seed 1 --designs a_no_rule   # repeatability check of r1's design (a)
    python run.py --run dev --seed 1 --dev     # the dev cases, before the freeze (never reported)

Before the first request the run takes the shared Ollama lock (a directory, created with mkdir and
never taken over), waits for 60 s with no other client on port 11434 and no change to the server log,
and unloads the model. It unloads the model again at the end, and counts the /api/chat lines the
server logged during the run, to compare with its own number of calls.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import requests

from freeze import check_frozen
from prompts import DESIGNS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL = "llama3.2:3b"
NUM_PREDICT = 600
LOCK = Path(os.environ.get("TMPDIR", "/tmp")) / "snehalagrawal-ollama.lock"
SERVER_LOG = Path.home() / ".ollama" / "logs" / "server.log"
QUIET_SECONDS = 60


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def other_clients() -> list[str]:
    """Established TCP connections to port 11434, other than the server's listening socket."""
    out = subprocess.run(["lsof", "-nP", "-iTCP:11434"], capture_output=True, text=True).stdout
    return [line for line in out.splitlines()[1:] if "LISTEN" not in line]


def log_size() -> int:
    return SERVER_LOG.stat().st_size if SERVER_LOG.exists() else -1


def take_lock(run_name: str) -> None:
    while True:
        try:
            LOCK.mkdir()
            break
        except FileExistsError:
            print(f"Ollama lock held by another session ({LOCK}); waiting.", flush=True)
            time.sleep(15)
    (LOCK / "owner.json").write_text(json.dumps({
        "owner": "prompt-engineering-patterns/01-reply-language", "run": run_name, "pid": os.getpid(), "since": now()}))


def release_lock() -> None:
    (LOCK / "owner.json").unlink(missing_ok=True)
    LOCK.rmdir()


def wait_quiet() -> None:
    """Waits until there has been no client connection and no server-log change for QUIET_SECONDS."""
    quiet_since, size = time.monotonic(), log_size()
    while time.monotonic() - quiet_since < QUIET_SECONDS:
        time.sleep(5)
        clients, new_size = other_clients(), log_size()
        if clients or new_size != size:
            print("Ollama is busy (a client is connected or the server log changed); waiting.", flush=True)
            quiet_since, size = time.monotonic(), new_size


def unload() -> None:
    requests.post(f"{BASE_URL}/api/generate", json={"model": MODEL, "keep_alive": 0}, timeout=60).raise_for_status()


def chat(messages: list[dict], seed: int) -> dict:
    response = requests.post(f"{BASE_URL}/api/chat", json={
        "model": MODEL, "messages": messages, "stream": False,
        "options": {"seed": seed, "num_predict": NUM_PREDICT},
    }, timeout=600)
    response.raise_for_status()
    return response.json()


def environment() -> dict:
    tags = requests.get(f"{BASE_URL}/api/tags", timeout=30).json()["models"]
    model = next(m for m in tags if m["name"] == MODEL)
    sysctl = lambda key: subprocess.run(["sysctl", "-n", key], capture_output=True, text=True).stdout.strip()  # noqa: E731
    power = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout.splitlines()[0]
    return {
        "ollama_version": requests.get(f"{BASE_URL}/api/version", timeout=30).json()["version"],
        "model": MODEL, "model_digest": model["digest"], "model_details": model.get("details"),
        "endpoint": "/api/chat", "options": {"seed": "run seed", "num_predict": NUM_PREDICT, "other sampling": "Ollama defaults"},
        "python": platform.python_version(), "requests": requests.__version__,
        "machine": f"{sysctl('machdep.cpu.brand_string')}, {int(sysctl('hw.memsize')) // 2**30} GB",
        "os": f"macOS {platform.mac_ver()[0]}", "power": power, "load_average": os.getloadavg(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", required=True, help="run name; each name is used once")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--designs", default=",".join(DESIGNS), help="comma-separated, in this order")
    parser.add_argument("--dev", action="store_true", help="run the dev cases (before the freeze; never reported)")
    args = parser.parse_args()

    out_dir = ROOT / "runs" / args.run
    if out_dir.exists():
        sys.exit(f"{out_dir} exists: each run name is used once.")
    if not args.dev:
        check_frozen()
    cases_file = ROOT / "data" / ("dev_cases.json" if args.dev else "cases.json")
    cases = json.loads(cases_file.read_text())
    help_center = json.loads((ROOT / "data" / "help_center.json").read_text())["documents"]
    help_center["account"] = cases["account_document"]
    designs = args.designs.split(",")

    take_lock(args.run)
    try:
        wait_quiet()
        env = environment()
        if not env["power"].startswith("Now drawing from 'AC Power'"):
            sys.exit(f"Not on AC power: {env['power']}")
        start, size_before = now(), log_size()
        unload()
        out_dir.mkdir(parents=True)
        calls = 0
        with (out_dir / "replies.jsonl").open("w") as out:
            for design in designs:
                for case in cases["cases"]:
                    documents = [(doc_id, help_center[doc_id]) for doc_id in case["documents"]]
                    msgs, decided = DESIGNS[design](case["turns"], documents)
                    t0 = time.monotonic()
                    reply = chat(msgs, args.seed)
                    calls += 1
                    out.write(json.dumps({
                        "run": args.run, "seed": args.seed, "design": design, "case": case["id"],
                        "decided_language": decided,
                        "request_sha256": hashlib.sha256(json.dumps(msgs, ensure_ascii=False).encode()).hexdigest(),
                        "reply": reply["message"]["content"], "done_reason": reply.get("done_reason"),
                        "prompt_tokens": reply.get("prompt_eval_count"), "output_tokens": reply.get("eval_count"),
                        "seconds": round(time.monotonic() - t0, 2),
                    }, ensure_ascii=False) + "\n")
                    print(f"{design} {case['id']} {reply.get('eval_count')} tokens", flush=True)
        unload()
        end = now()
        appended = SERVER_LOG.read_bytes()[size_before:].decode(errors="replace") if size_before >= 0 else ""
        log_chat_lines = sum(1 for line in appended.splitlines() if '"/api/chat"' in line)
        run_info = {
            "run": args.run, "seed": args.seed, "designs": designs, "cases_file": cases_file.name,
            "cases": len(cases["cases"]), "calls": calls, "started": start, "ended": end,
            "command": f"python run.py {' '.join(sys.argv[1:])}",
            "server_log_chat_lines": log_chat_lines, "isolated": log_chat_lines == calls,
            **env,
        }
        (out_dir / "run.json").write_text(json.dumps(run_info, indent=1, ensure_ascii=False) + "\n")
        print(f"\n{calls} calls, server log shows {log_chat_lines} /api/chat lines ({'isolated' if log_chat_lines == calls else 'NOT ISOLATED'})")
    finally:
        release_lock()


if __name__ == "__main__":
    main()
