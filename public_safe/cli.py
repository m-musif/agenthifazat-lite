"""Public candidate: explicit-pack, synthetic-only, bounded CLI."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
try:
    from public_safe.core import MAX_FIXTURE_BYTES
except ImportError:
    from core import MAX_FIXTURE_BYTES

WORKER_TIMEOUT_SECONDS = 20
MAX_OUTPUT_BYTES = 200_000

def main(argv=None):
    parser = argparse.ArgumentParser(description="Public generic evaluation preview")
    parser.add_argument("--pack", required=True, help="Explicit authorized JSON pack")
    parser.add_argument("--stdin", action="store_true", help="JSON fixture from stdin")
    args = parser.parse_args(argv)
    if not args.stdin:
        parser.print_usage(sys.stderr)
        return 2
    try:
        fixture = sys.stdin.buffer.read(MAX_FIXTURE_BYTES + 1)
        if len(fixture) > MAX_FIXTURE_BYTES or not fixture:
            raise ValueError("Invalid fixture size")
        worker = Path(__file__).resolve().with_name("worker.py")
        pack_path = Path(args.pack).resolve(strict=True)
        env = os.environ.copy()
        for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONUSERBASE"):
            env.pop(key, None)
        env["PYTHONNOUSERSITE"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        completed = subprocess.run(
            [sys.executable, "-S", str(worker), str(pack_path)],
            input=fixture, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=str(worker.parent), env=env, timeout=WORKER_TIMEOUT_SECONDS,
            check=False)
        if completed.returncode != 0 or not completed.stdout or len(completed.stdout) > MAX_OUTPUT_BYTES:
            raise ValueError("Worker rejected evaluation")
        result = json.loads(completed.stdout)
        if (not isinstance(result, dict) or set(result) !=
                {"findings", "summary", "policy", "legacy_scanner_used"}
                or not isinstance(result["summary"], dict)
                or result["summary"].get("total") != 50):
            raise ValueError("Invalid worker result")
    except (ValueError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError,
            TypeError, RecursionError):
        print("CLI ERROR: Input or evaluation rejected.", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(completed.stdout + b"\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
