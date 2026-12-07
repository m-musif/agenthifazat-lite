"""Subprocess evaluation engine; deadline enforced by CLI parent."""
import json
import sys
from pathlib import Path
try:
    from public_safe.core import (MAX_FIXTURE_BYTES, InvalidEvaluation, evaluate_files)
except ImportError:
    from core import (MAX_FIXTURE_BYTES, InvalidEvaluation, evaluate_files)

def main():
    if len(sys.argv) != 2:
        return 2
    try:
        data = sys.stdin.buffer.read(MAX_FIXTURE_BYTES + 1)
        output = evaluate_files(Path(sys.argv[1]), data)
        sys.stdout.write(json.dumps(output, ensure_ascii=True, allow_nan=False))
        return 0
    except (InvalidEvaluation, OSError, ValueError, TypeError, RecursionError):
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
