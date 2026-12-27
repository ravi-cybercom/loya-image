#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Report which plugins of the official digiKam 9.2.0 are missing from a build.

Usage: compare_plugins.py <directory of the build> [--strict]

Plugins are compared by file name, because the build tree and the installed
application use different directories. With --strict, the exit code is 1 when
a digiKam plugin is missing. Video was removed on purpose, so its plugins are
not expected.
"""

import sys
from pathlib import Path

VIDEO = ("Generic_VideoSlideShow_Plugin.dll", "multimedia/")


def main():
    args = [a for a in sys.argv[1:] if a != "--strict"]

    if len(args) != 1 or not Path(args[0]).is_dir():
        sys.exit(__doc__)

    listing = Path(__file__).with_name("plugins-9.2.0.txt").read_text(encoding="utf-8").split("\n")
    expected = [line.strip() for line in listing if line.strip() and not any(v in line for v in VIDEO)]
    built = {p.name.lower() for p in Path(args[0]).rglob("*.dll")}

    if not built:
        sys.exit(f"No library found in {args[0]}")

    missing = [e for e in expected if e.rsplit("/", 1)[-1].lower() not in built]
    own = [m for m in missing if m.startswith("digikam/")]
    other = [m for m in missing if not m.startswith("digikam/")]

    print(f"Expected {len(expected)} plugins, missing {len(missing)}")

    for title, items in (("digiKam plugins", own), ("Qt and other plugins", other)):
        print(f"\nMissing {title}: {len(items)}")

        for item in items:
            print(f"  {item}")

    sys.exit(1 if own and "--strict" in sys.argv else 0)


if __name__ == "__main__":
    main()
