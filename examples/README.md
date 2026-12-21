# One minute of MECRA 4

Listen in this order. The files share a source interval, so the edits finish at different times.

| File | Duration | Origin |
|---|---:|---|
| [tipik_ham.wav](tipik_ham.wav) | 60.00 s | Equal-weight mono mix from 01:18:56 through 01:19:56 |
| [tipik_eren.wav](tipik_eren.wav) | 41.72 s | Corresponding passage of the published edit |
| [tipik_urun.wav](tipik_urun.wav) | 45.88 s | Corresponding passage of the full-file product render |

This is a **post-hoc illustration**. The selected window has 12 errors among 147 scored units, close to the mixed episode’s error rate. The selection used the reference and predictions. See [window statistics](../results/deploy/demo_windows.csv) and [time mappings](../results/deploy/demo.csv).

The speakers permitted inclusion of these three excerpts in the project. No general audio reuse license is granted. The failure clip and full recordings remain private.

With the [local product dependencies](../README.md#local-editor) installed, run this from the repository root.

```sh
python -m podcast_cut_tr edit examples/tipik_ham.wav --out reproduction/example
```

A standalone minute changes ASR context, the local energy estimate and the words around the boundaries. Its fresh render can differ from the excerpt cut out of the full episode. For audio-free verification use the [saved decisions](../README.md#audio-free-reproduction).
