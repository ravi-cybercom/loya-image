#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Download all prebuilt KDE Craft packages into the download folder of a Craft installation.

Usage: fetch_prebuilt.py <Craft folder> <cache version> <cache path>

Craft compiles a package itself, which takes hours, when one download fails. With every file
already in place, that cannot happen. Each file is compared with its published SHA-256.
"""

import concurrent.futures
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

SERVER = "https://cdn.files.kde.org/craft/Qt6"


def get(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as reply:
                return reply.read()
        except OSError as error:
            print(f"attempt {attempt + 1}: {url}: {error}")
            time.sleep(3 * (attempt + 1))

    raise RuntimeError(f"cannot download {url}")


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)

    root, version, path = sys.argv[1:]
    base = f"{SERVER}/{version}/{path}"
    target = Path(root) / "download/cache" / version / path
    packages = next(iter(json.loads(get(f"{base}/manifest.json"))["packages"].values()))

    def fetch(package):
        entry = package["build"][0]["files"]["Binary"]
        name = entry["fileName"].replace("\\", "/")
        data = get(f"{base}/{name}")

        if hashlib.sha256(data).hexdigest() != entry["checksum"]:
            raise RuntimeError(f"wrong checksum: {name}")

        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(data)
        return len(data)

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        sizes = list(pool.map(fetch, packages))

    # Identifies this set of packages: a compiled digiKam can only be used again with the same set.

    checksums = sorted(package["build"][0]["files"]["Binary"]["checksum"] for package in packages)
    (Path(root) / "download/packages.id").write_text(hashlib.sha256("".join(checksums).encode()).hexdigest())

    print(f"{len(sizes)} packages, {sum(sizes) >> 20} MB, all checksums correct")


if __name__ == "__main__":
    main()
