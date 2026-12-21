"""Fail on images over a size budget. Usage: check_image_size.py [--max-kb N] FILE..."""

import argparse
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-kb", type=int, default=1024)
    parser.add_argument("files", nargs="*")
    args = parser.parse_args()

    failed = False
    for name in args.files:
        size_kb = Path(name).stat().st_size / 1024
        if size_kb > args.max_kb:
            print(f"{name}: {size_kb:.0f} KB exceeds {args.max_kb} KB")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
