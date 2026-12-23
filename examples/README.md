# Two passages of MECRA 4

## Listening example: before and after

| File | Duration | Origin |
|---|---:|---|
| [listening_raw.wav](listening_raw.wav) | 14.60 s | Mono mix from 00:18:55.82 through 00:19:10.42 |
| [listening_tool.wav](listening_tool.wav) | 11.04 s | The same passage in the full-episode edit of the current tool, with speech protection |

This is the clip played in the presentation. It was **chosen after listening, because it sounds clean**. It does not represent the average result. [listening_cuts.csv](listening_cuts.csv) lists the removed spans. This command applies them to the raw excerpt, checks the output and counts the scored units ([result](../post-hoc/results/listening_example.csv)). It needs NumPy and SoundFile.

```sh
python3 -B post-hoc/listening_example.py
```

## Typical passage: one minute

Listen in this order. The files share a source interval, so the edits finish at different times.

| File | Duration | Origin |
|---|---:|---|
| [tipik_ham.wav](tipik_ham.wav) | 60.00 s | Equal-weight mono mix from 01:18:56 through 01:19:56 |
| [tipik_eren.wav](tipik_eren.wav) | 41.72 s | Corresponding passage of the published edit |
| [tipik_urun.wav](tipik_urun.wav) | 45.88 s | Corresponding passage of the full-file product render, before the speech protection rule |

This is a **post-hoc illustration**. The selected window has 12 errors among 147 scored units, close to the mixed episode’s error rate. The selection used the reference and predictions. See [window statistics](../results/deploy/demo_windows.csv) and [time mappings](../results/deploy/demo.csv).

The speakers permitted inclusion of these excerpts in the project. No general audio reuse license is granted. The failure clip and full recordings remain private.

With the [local product dependencies](../README.md#local-editor) installed, run this from the repository root.

```sh
python -m autocut edit examples/tipik_ham.wav --out reproduction/example
```

A standalone minute changes ASR context, the local energy estimate and the words around the boundaries. Its fresh render can differ from the excerpt cut out of the full episode. For audio-free verification use the [saved decisions](../README.md#audio-free-reproduction).

## A degraded input that fails

`add_noise.py` adds white noise at 10 dB SNR to the raw excerpt. The seed is fixed and the script prints the SHA-256 of the result, which should start with `dc0c0742`. It needs only the Python standard library. The second command needs the local product.

```sh
python3 -B examples/add_noise.py reproduction/noisy.wav
.venv/bin/python -m autocut edit reproduction/noisy.wav --out reproduction/noisy-output
```

Expected behaviour, recorded on 22 December 2026 with commit `85b1401` ([noisy_result.csv](noisy_result.csv)): the tool prints "This recording looks noisy. Fewer cuts may be made." and returns 58.80 of the 60 seconds, with 2 model cuts and no pause cuts. The clean excerpt gives 47.51 seconds, with 13 model cuts and 13 pause cuts. `model_selected_units` counts the units that the model votes to cut, before the speech protection rule. The transcript shrinks from 160 to 140 words. This is one passage and one noise level, so it illustrates the failure and does not measure robustness. The robustness results are in section 6.3 of the report.
