#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check that a Windows application folder contains every library it needs.

Usage: pe_imports.py <application folder>

Every .exe and .dll is read (never run). A library that is needed but is neither
in the folder nor a part of Windows is reported, and the exit code is then 1.
"""

import os
import struct
import sys
from pathlib import Path

# Installed by many programs into the Windows folder, but absent from a new Windows.
NOT_WINDOWS = ("msvcp", "vcruntime", "concrt", "vcomp", "vccorlib", "mfc1", "ucrtbased", "libomp", "openal")


def imports(path):
    """Return (needed, delayed): lower case names of the libraries that a PE file links to."""

    data = Path(path).read_bytes()

    if data[:2] != b"MZ":
        return set(), set()

    pe = struct.unpack_from("<I", data, 0x3C)[0]

    if data[pe:pe + 4] != b"PE\0\0":
        return set(), set()

    sections, opt_size = struct.unpack_from("<H12xH", data, pe + 6)
    opt = pe + 24
    plus = struct.unpack_from("<H", data, opt)[0] == 0x20B
    count = struct.unpack_from("<I", data, opt + (108 if plus else 92))[0]
    dirs = opt + (112 if plus else 96)
    table = [struct.unpack_from("<8x4I", data, opt + opt_size + 40 * i) for i in range(sections)]

    def offset(rva):
        for vsize, vaddr, rsize, raw in table:
            if vaddr <= rva < vaddr + max(vsize, rsize):
                return raw + rva - vaddr
        return None

    def names(index, size, field):
        found = set()

        if index >= count:
            return found

        rva = struct.unpack_from("<I", data, dirs + 8 * index)[0]
        pos = offset(rva) if rva else None

        while pos is not None and pos + size <= len(data):
            name = struct.unpack_from("<I", data, pos + field)[0]
            start = offset(name) if name else None

            if start is None:
                break

            found.add(data[start:data.index(b"\0", start)].decode("ascii", "replace").lower())
            pos += size

        return found

    return names(1, 20, 12), names(13, 32, 4)


def is_windows(name, system=Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"):
    if name.startswith(("api-ms-win-", "ext-ms-")):
        return True

    return not name.startswith(NOT_WINDOWS) and (system / name).is_file()


def check(folder):
    """Return (number of files, {missing library: files that need it}, same for delayed)."""

    files = [p for p in Path(folder).rglob("*") if p.suffix.lower() in (".exe", ".dll")]
    present = {p.name.lower() for p in files}
    missing, delayed = {}, {}

    for path in files:
        need, late = imports(path)

        for names, result in ((need, missing), (late - need, delayed)):
            for name in names:
                if name not in present and not is_windows(name):
                    result.setdefault(name, []).append(path.name)

    return len(files), missing, delayed


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        sys.exit(__doc__)

    count, missing, delayed = check(sys.argv[1])

    if not count:
        sys.exit(f"No program or library in {sys.argv[1]}")

    print(f"{count} files checked, {len(missing)} libraries missing")

    for title, items in (("Missing", missing), ("Missing, needed only by some functions", delayed)):
        for name, users in sorted(items.items()):
            print(f"{title}: {name} (used by {', '.join(sorted(users)[:4])})")

    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
