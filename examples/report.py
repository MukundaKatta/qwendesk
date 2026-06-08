"""Send a message to qwendesk from any client.

Requires the ``requests`` package (``pip install requests``).

Usage:
    QWENDESK_URL=https://your-app python examples/report.py "I was charged twice"

Exits non-zero on a transport error or a non-2xx response so it can be wired
into shell pipelines.
"""
import os
import sys

import requests

BASE = os.environ.get("QWENDESK_URL", "http://localhost:8000")
message = " ".join(sys.argv[1:]) or "The export button throws a 500 error every time."


def main() -> int:
    try:
        resp = requests.post(f"{BASE}/api/triage", json={"message": message}, timeout=30)
    except requests.RequestException as exc:
        print(f"request failed: {exc}", file=sys.stderr)
        return 2
    print(resp.status_code)
    try:
        print(resp.json())
    except ValueError:
        print(resp.text)
    return 0 if resp.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
