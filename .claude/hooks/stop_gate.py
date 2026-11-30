"""Stop hook: the agent cannot call a turn finished while tests or type checks are red.

`stop_hook_active` is set when the agent is already continuing because of this hook;
we let it stop then, otherwise a permanently broken test would loop forever.
"""

import json
import subprocess
import sys

CHECKS = [
    ["pytest", "-q", "-x", "--no-header"],
    ["mypy"],
]
TAIL_LINES = 40


def main() -> int:
    # utf-8-sig: PowerShell pipes prepend a BOM, plain json.load crashes on it.
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
    if payload.get("stop_hook_active"):
        return 0

    for command in CHECKS:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            tail = "\n".join((result.stdout + result.stderr).splitlines()[-TAIL_LINES:])
            print(f"{' '.join(command)} failed, the work is not done:\n{tail}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
