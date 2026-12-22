# Auto-Cut Mac app (post-submission)

A native window for the local Auto-Cut editor. It is not part of the submitted project (tag `submission`) and changes nothing in it.

```sh
./build.sh                 # uses the repository this folder is in
./build.sh /path/to/project
```

Building needs the Xcode command line tools and a project folder in which `scripts/setup_app.sh` was run. The app uses that folder's Python environment, code and models. If the folder moves, the app asks for it at the next start. The log is `~/Library/Logs/Auto-Cut.log`.

`Auto-Cut.app/Contents/MacOS/Auto-Cut --self-test DIR` edits the bundled sample and writes the results and a picture of the window to an existing folder `DIR`.
