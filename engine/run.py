"""
Runs the whole engine: download the data, then score it.

    python engine/run.py
"""
import sys

import fetch
import score

if __name__ == "__main__":
    try:
        fetch.main()
    except Exception as exc:  # noqa: BLE001
        print(f"FETCH FAILED: {exc}")
        sys.exit(1)
    score.main()
