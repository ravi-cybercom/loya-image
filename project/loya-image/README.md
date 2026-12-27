# Loya Image

A Windows build of [digiKam](https://www.digikam.org), made from its public source code.

* `upstream` holds unmodified digiKam releases. `main` holds this distribution.
* To move to a new digiKam version, commit the new release to `upstream`, then merge `upstream` into `main`.

## Changes from digiKam

* The online updater reads this repository's Releases page, and never accepts invalid certificates.
* The updater installs the new version without questions and opens it again.
* The installer uses the product name "Loya Image", so it does not remove an installed digiKam.

## What a release must contain

The updater looks for these files. A release for version `9.2.0.1` has the tag `v9.2.0.1`.

| File | Content |
| --- | --- |
| `release.yml` | One line: `version: 9.2.0.1` |
| `digiKam-9.2.0.1-Qt6-Win64.exe` | The installer |
| `digiKam-9.2.0.1-Qt6-Win64.exe.sha256` | The SHA-256 of the installer, in lower case |

Raise `DIGIKAM_BUILD_NUMBER` in `CMakeLists.txt` for each release. The updater only sees releases that anyone can download, so the repository must be public.

## Licence

digiKam is distributed under the GNU General Public License, version 2 or later. See `COPYING` and `LICENSES`. The copyright notices of the digiKam authors stay in each file.

## No video

This build is for photos only. It is compiled with `-DENABLE_MEDIAPLAYER=OFF`: no video player, no video
thumbnails, no video slide show plugin, and no music in the Presentation tool. FFmpeg is not included.
Video files in an album stay where they are and are listed with a plain icon.
