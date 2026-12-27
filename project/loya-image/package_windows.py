#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Collect a compiled digiKam and everything it needs into one folder.

Usage: package_windows.py --install <dir> --craft <dir> --magick <dir> --exiftool <dir> --bundle <dir>

The result has the layout that project/bundles/vcpkg/installer/digikam.nsi expects.
Packaging stops with an error when a required file or library is missing.
"""

import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from pe_imports import check, imports, is_windows  # noqa: E402

SOURCE = Path(__file__).resolve().parents[2]
VCPKG = SOURCE / "project/bundles/vcpkg"

# ImageMagick formats that digiKam reads with its own code (same list as 04-build-installer.sh).
OWN_CODERS = "dng exr gif hdr heic jp2 jpeg jxl ora pcx pdf png psd raw svg tga tiff video wbmp webp xcf".split()

# Qt plugins that are never loaded here. This application has no video, so multimedia is one of them.
SKIPPED_PLUGINS = {"designer", "qmllint", "qmlls", "qmltooling", "kf6", "ktexteditor", "purpose", "multimedia"}

# Without one of these, a part of the application does not work.
REQUIRED = """
plugins/platforms/qwindows.dll plugins/styles/breeze6.dll plugins/iconengines/qsvgicon.dll
plugins/iconengines/KIconEnginePlugin.dll plugins/imageformats/qjpeg.dll plugins/tls/qschannelbackend.dll
plugins/sqldrivers/qsqlite.dll plugins/sqldrivers/qsqlmysql.dll
resources/icudtl.dat resources/qtwebengine_resources.pak translations/qtwebengine_locales/en-US.pak
data/lensfun/version_2/timestamp.txt
""".split()

DATA = {
    "digikam": True, "showfoto": True, "kxmlgui5": True, "locale": True, "lensfun": True, "icons": True,
    "knotifications6": False, "solid": False, "applications": False, "kstyle": False, "kf6": False,
}


def find(name, roots):
    for root in roots:
        if (root / name).exists():
            return root / name
    return None


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)

    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.pdb", "*.lib"))
    else:
        shutil.copy2(src, dst)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)

    for name in ("install", "craft", "magick", "exiftool", "bundle"):
        parser.add_argument(f"--{name}", type=Path, required=True)

    args = parser.parse_args()
    bundle, errors = args.bundle, []

    if bundle.exists() and any(bundle.iterdir()):
        sys.exit(f"{bundle} is not empty")

    trees = [args.install, args.craft]

    def need(names, target, roots, required=True):
        src = next((f for n in names for f in [find(n, roots)] if f), None)

        if src:
            copy(src, bundle / target)
        elif required:
            errors.append(f"not found: {' or '.join(names)}")
        else:
            print(f"not present, skipped: {names[0]}")

    # Programs

    for exe, required in (("digikam.exe", True), ("showfoto.exe", True), ("QtWebEngineProcess.exe", True),
                          ("kbuildsycoca6.exe", True), ("snoretoast.exe", True)):
        need([f"bin/{exe}", f"lib/qt6/libexec/{exe}", f"libexec/{exe}"], exe, trees, required)

    # Data. Both trees are merged, because translations come from digiKam and from the KDE libraries.

    for name, required in DATA.items():
        found = False

        for root in reversed(trees):
            for place in (root / "share" / name, root / "bin/data" / name, root / "ProgramData" / name):
                if place.is_dir():
                    copy(place, bundle / "data" / name)
                    found = True

        if required and not found:
            errors.append(f"data folder not found: {name}")

    # Craft puts the files of the web engine next to the programs.

    for pattern in ("*.pak", "icudtl.dat", "v8_context_snapshot.bin"):
        for path in (args.craft / "bin").glob(pattern):
            copy(path, bundle / "resources" / path.name)

    if (args.craft / "resources").is_dir():
        copy(args.craft / "resources", bundle / "resources")

    need(["translations", "bin/translations", "share/qt6/translations"], "translations", [args.craft])
    copy(VCPKG / "data/qt.conf", bundle / "qt.conf")
    copy(VCPKG / "data/opengl32sw.dll", bundle / "opengl32sw.dll")
    copy(VCPKG / "data/freedesktop.org.xml", bundle / "share/mime/packages/freedesktop.org.xml")
    copy(SOURCE / "project/bundles/common/breeze.rcc", bundle / "breeze.rcc")
    copy(SOURCE / "LICENSES", bundle / "data/licenses")
    copy(SOURCE / "project/loya-image/README.md", bundle / "README.txt")

    for pattern in ("assistant*", "designer*", "linguist*", "qt_help*"):
        for path in (bundle / "translations").glob(pattern):
            path.unlink()

    # Plugins: Qt and KDE first, then digiKam

    for root in reversed(trees):
        for place in (root / "plugins", root / "lib/plugins", root / "lib/qt6/plugins"):
            if place.is_dir():
                for item in place.iterdir():
                    if item.is_dir() and item.name not in SKIPPED_PLUGINS:
                        copy(item, bundle / "plugins" / item.name)

                for extra, target in (("kf6/sonnet", "kf6/sonnet"), ("kiconthemes6/iconengines", "iconengines")):
                    if (place / extra).is_dir():
                        copy(place / extra, bundle / "plugins" / target)

    # A debug library cannot be loaded on a computer without Visual Studio.

    for path in list((bundle / "plugins").rglob("*.dll")):
        if any(re.fullmatch(r"(qt6\w+d|msvcp\d+d|ucrtbased)\.dll", n) for n in imports(path)[0]):
            print(f"debug library removed: {path.name}")
            path.unlink()

    # Programs with their own library folders

    magick = [p for p in (args.magick, args.magick / "modules/coders", args.magick / "modules/filters") if p.is_dir()]

    for folder in magick:
        for pattern in ("CORE_RL_*.dll", "IM_MOD_RL_*.dll", "FILTER_*.dll"):
            for path in folder.glob(pattern):
                if path.name.lower() not in {f"im_mod_rl_{c}_.dll" for c in OWN_CODERS}:
                    copy(path, bundle / path.name)

    if not list(bundle.glob("CORE_RL_*.dll")):
        errors.append("ImageMagick libraries not found")

    exiftool = next((p for n in ("exiftool(-k).exe", "exiftool.exe") for p in args.exiftool.rglob(n)), None)

    if exiftool and (exiftool.parent / "exiftool_files").is_dir():
        copy(exiftool, bundle / "exiftool.exe")
        copy(exiftool.parent / "exiftool_files", bundle / "exiftool_files")
    else:
        errors.append("ExifTool not found")

    # Libraries: follow the imports of every file until nothing new is needed

    places = [r / d for r in trees for d in ("bin", "lib", "lib/mariadb")] + magick
    system = Path(r"C:\Windows\System32")
    runtime = ("msvcp", "vcruntime", "concrt", "vcomp", "vccorlib")
    available = {}

    for place in places:
        if place.is_dir():
            for path in place.glob("*.dll"):
                available.setdefault(path.name.lower(), path)

    queue = [p for p in bundle.rglob("*") if p.suffix.lower() in (".exe", ".dll")]
    present = {p.name.lower() for p in queue}

    while queue:
        now, late = imports(queue.pop())

        for name in now | late:
            if name in present:
                continue

            src = available.get(name)

            if not src and name.startswith(runtime) and (system / name).is_file():
                src = system / name

            if src and not (is_windows(name) and src.parent == system):
                copy(src, bundle / src.name)
                present.add(name)
                queue.append(bundle / src.name)

    # The FFmpeg that KDE prebuilds contains parts that may not be redistributed.

    errors += [f"FFmpeg must not be in the package: {p.name}" for pattern in ("avcodec*", "avformat*", "ffmpeg*")
               for p in bundle.rglob(pattern) if p.suffix.lower() in (".dll", ".exe")]

    # Libraries that are loaded by name while running, so no file mentions them

    for pattern in ("libcrypto-3*.dll", "libssl-3*.dll", "ggml-cpu*.dll"):
        for path in (args.craft / "bin").glob(pattern):
            copy(path, bundle / path.name)

    errors += [f"file not found: {name}" for name in REQUIRED if not (bundle / name).is_file()]
    count, missing, delayed = check(bundle)
    print(f"{count} programs and libraries, {sum(f.stat().st_size for f in bundle.rglob('*') if f.is_file()) >> 20} MB")

    for name, users in sorted(delayed.items()):
        print(f"needed only by some functions, not found: {name} ({', '.join(users[:3])})")

    errors += [f"library not found: {name} (used by {', '.join(users[:3])})" for name, users in sorted(missing.items())]

    if errors:
        sys.exit("The package is not complete:\n  " + "\n  ".join(errors))

    print("The package is complete")


if __name__ == "__main__":
    main()
