# Auto-Cut Mac app (post-submission)

A native window for the local Auto-Cut editor. It is not part of the submitted project (tag `submission`).

```sh
sh scripts/setup_app.sh
mac-app/build.sh
```

Building needs Apple silicon, the Xcode command line tools and a relocatable Python 3.12, such as a [python-build-standalone](https://github.com/astral-sh/python-build-standalone) release. The script copies Python, the packages, the editor and the frozen classifier into `Auto-Cut.app` (about 1.6 GB), so the app does not need this repository afterwards. It stops if the interpreter still loads files from elsewhere. Another prepared environment can be given as an argument.

Pip selects packages for the Mac that builds the app. The script reads their lowest macOS version and writes it into the app.

The first edit downloads 3.3 GB of models to `Auto-Cut/models` in the user's Application Support folder. Everything else runs offline. The log opens from Help > Show Log.

## Downloadable version

`mac-app/build.sh --release` needs no environment. It downloads a pinned Python and the pinned packages for macOS 14, leaves out the sample recording, checks that no file names the builder's home folder, and makes `Auto-Cut-VERSION-arm64.dmg` with its SHA-256 file. The app is not notarized, so macOS blocks its first start. [FIRST-START.txt](FIRST-START.txt) has the steps and is also in the disk image.

The app contains third-party software. Each package keeps its license in its `.dist-info` folder under `Contents/Resources/python`. libsndfile and soxr are under the LGPL, and their libraries can be replaced there.

## Differences from the submitted editor

- Accepts M4A, MP3, AAC, MP4, AIFF, CAF and FLAC. macOS converts them to 24-bit WAV first.
- Shortens silence at the start and end to 0.5 seconds. In the command line this is off by default (`--trim-ends`).
- Speech protection can be turned off in the window, and the result shows how much speech it kept.
- An edit can be cancelled. If the editor stops, the app offers to restart it.
- Reports a missing connection or a full disk in the window.

The frozen classifier and its thresholds are unchanged. Without these options, the command line gives the same edit as the submitted version.

## Self-test

`Auto-Cut.app/Contents/MacOS/Auto-Cut --self-test DIR [--input FILE]` stops and restarts the editor, then edits `FILE` or the bundled sample (not in the downloadable version) through the window. It writes the results and a picture of the window to the existing folder `DIR`.
