# Third-party software, models and recordings

## Recut Türkçe

The main word-timed transcripts can be produced with `Kaynak/motor/transkript.py` from Recut Türkçe, the author's earlier project, in the Python environment installed for that application. The [embedded engine](autocut/asr/SOURCE.md) of Auto-Cut was taken from Recut Türkçe. Model weights are not stored in Git. The external call described here belongs to the original research pipeline.

`scripts/transcribe.py` calls the engine in a separate process. Episode and speaker names, together with the existing MECRA and general name library, are given as hints. In the multi-microphone workflow, silences are skipped temporarily and the timestamps are mapped back to the source recording. After both speakers are transcribed, the engine's `--dolgu` (filler) step is applied.

## Comparison transcripts

The plain condition uses `mlx-whisper` from the same Python environment with the local large-v3-turbo weights. The weights of the other condition are the files `weights.npz` and `config.json` from the pinned revision of [mlx-community/whisper-small-mlx](https://huggingface.co/mlx-community/whisper-small-mlx/tree/45f3915923c7a79a5a5b5a7d909d39aeb0e5630e). Both files are kept under `data/raw/models/whisper-small/`. Both comparisons give the same 16 kHz mono PCM data to MLX Whisper directly, in five-minute blocks. Name hints, silence skipping, second listening, hallucination removal and filler insertion are off.

## Running the transcription

Run from the repository root with Python 3.12 and NumPy.

```sh
python3 -B scripts/transcribe.py recut plain small
python3 -B scripts/test_units.py
python3 -B scripts/build_units.py
```

The same command skips transcripts that are already complete and have timing records. Use a new working directory when the input or the model changes. In `results/resources.csv`, RTF is the processing time divided by the raw duration of that microphone. `decode` is the shared conversion that runs once, `recut` is the main engine and `fillers` is the last pass, which uses both speakers. The peak resident memory of the subprocesses is measured in bytes with macOS `time -l`. The shared audio conversion runs in the main process, so its memory field is empty.

## Independent recordings

Section 6.9 of the report uses ten-minute excerpts of five shows from the Internet Archive. The recordings are not redistributed here. [external_check.py](post-hoc/external_check.py) downloads them and checks their SHA-1 values.

| Recording | Creator | Source | Licence |
|---|---|---|---|
| Gerisi Hikaye 4 | Galip Dursun, Demokan Atasoy, Işın Beril Tetik | [archive.org/details/GerisiHikayeBolum4](https://archive.org/details/GerisiHikayeBolum4) | CC0 1.0 |
| Gözlem Odası, 11 November 2015 | Ufuk Ceylan, Ömer Çıracıoğlu | [archive.org/details/gozlem_odasi_tasarimci_201607](https://archive.org/details/gozlem_odasi_tasarimci_201607) | CC0 1.0 |
| Tuhaf Geçmiş, S02E05 | Tuhaf Studio | [archive.org/details/tgp-s02e05](https://archive.org/details/tgp-s02e05) | CC BY 4.0 |
| Müşterek Yerimiz 38 | Melike Selin Durmaz, Ulaş Bayraktar | [archive.org/details/MusterekYerimiz-38](https://archive.org/details/MusterekYerimiz-38) | CC BY 4.0 |
| Bahane, Bager Akbay and Zeynep Özkazanç, 3 January 2014 | Bahane | [archive.org/details/BahaneBagerAkbayZeynepOzkazanc03012014](https://archive.org/details/BahaneBagerAkbayZeynepOzkazanc03012014) | CC BY-SA 3.0 |
