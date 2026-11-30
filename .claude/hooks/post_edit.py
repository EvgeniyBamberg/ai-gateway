"""PostToolUse hook: format and lint the Python file the agent just edited.

Exit code 2 sends stderr back to the agent, so it fixes lint errors in the same turn
instead of leaving them for the reviewer.
"""

import json
import subprocess
import sys


def main() -> int:
    # utf-8-sig: PowerShell pipes prepend a BOM, plain json.load crashes on it.
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
    path = str(payload.get("tool_input", {}).get("file_path", ""))
    if not path.endswith(".py"):
        return 0

    # Fix first, then format: an autofix (e.g. removed import) can leave formatting debris.
    subprocess.run(["ruff", "check", "--fix", "--quiet", path], capture_output=True, check=False)
    subprocess.run(["ruff", "format", "--quiet", path], capture_output=True, check=False)
    lint = subprocess.run(["ruff", "check", path], capture_output=True, text=True, check=False)
    if lint.returncode != 0:
        print(f"ruff: problems left in {path}, fix them:\n{lint.stdout}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
