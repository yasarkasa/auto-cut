# Learning an editor’s cuts in Turkish podcasts

This project turns one conversational WAV into an edited mono WAV. It uses a Turkish transcript and speech features to estimate which words and untranscribed voiced regions an editor would remove. A separate rule shortens internal pauses. The editor runs locally and requires no Cutback input.

The training examples come from the source intervals that survived in an editor’s Premiere timelines. MECRA 1–3 supply the development folds. MECRA 4 is the held-out episode. The main classifier, **early**, combines XLS-R speech representations, prosody, Turkish BERT and lexical features. Its encoders are fixed. Scaling, PCA and logistic regression are fitted on training episodes.

The main experiment scores separate microphones. The standalone editor receives a single mix and combines five frozen decisions. These are different evaluations. You can verify the held-out table without the audio, encoders or Recut Türkçe. Three [authorized excerpts](examples/README.md) illustrate one minute of source material. The [independent review](docs/CODEX-REVIEW.md) documents limitations and post-hoc checks.

## Held-out MECRA 4 results

Corrections per 10 minutes equal 600 times the number of false and missed cuts divided by the raw duration in seconds. Lower is better. Of 13,940 units, 9,916 were scored. **Early** reduced the correction rate by 3.71 relative to audio alone. The paired 95% interval was [−7.00, −0.625]. It quantifies variation across windows within a single episode.

| System | Draft §6.2 | Recomputed rate | 95% interval |
|---|---:|---:|---:|
| **Early fusion** | **86.4** | **86.351296** | **71.5–99.9** |
| Audio | 90.1 | 90.061949 | 76.9–102.9 |
| Early without BERT | 90.1 | 90.145806 | 76.7–102.9 |
| Late fusion | 93.9 | 93.940315 | 80.3–106.7 |
| Early without XLS-R | 102.5 | 102.493685 | 87.4–116.5 |
| Text | 179.3 | 179.348225 | 158.6–199.1 |
| Duration and energy rule | 179.3 | 179.348225 | 158.5–199.1 |
| Lexical flags only | 179.3 | 179.348225 | 158.5–199.1 |
| Filler rule | 237.4 | 237.418895 | 211.4–261.9 |

The no-cut reference is 179.348225. Text makes very few cuts. The duration rule and lexical-only model make none.

Rates average the per-seed errors over seeds 0–4. Fixed rules have one row. The confidence intervals use 2,000 paired draws of 180-second source windows, with a shorter last window. The separate [deployment report](results/deploy/README.md) includes the post-hoc mono mix and POSER. The surviving MECRA 4 Cutback timeline may already contain manual edits. Cutback and the secondary `cutback+early` comparison are excluded from the primary claim.

## Audio-free reproduction

From the repository root, use standard CPython 3.9 or later. No installation, audio download or model loading is needed.

```sh
python3 -B evaluation/test_scoring.py
python3 -B scripts/reproduce.py test
```

The first command runs nine hand-written tests. The second verifies the [public files](data/public/README.md), expands the stored decisions, runs `evaluation/check_leakage.py` and `evaluation/score.py` as subprocesses, then checks all 43 rows against the archived clean CSV. It recomputes the seed-mean intervals and paired difference from the same window draws. Look in `reproduction/test/scores_test.csv` and `reproduction/test/section_6_2.csv`. Allow several minutes for the bootstrap. The scripts never import the evaluation package.

Other recorded populations use the same interface. The development command excludes Cutback on MECRA 3. The last command repeats the public post-hoc diagnostics with saved scores only.

```sh
python3 -B scripts/reproduce.py dev
python3 -B scripts/reproduce.py mecra4
python3 -B scripts/reproduce.py poser0
python3 -B scripts/reproduce.py poser2bonus
python3 -B post-hoc/review_diagnostics.py
```

The public inputs support decision-level scoring. Author-only transcript analyses include word classes, token lists, track energy and the editor’s exact source clip boundaries. Public users cannot reconstruct these from the text-free rows. Only the test decision vectors for all 100 shuffles are distributed, along with scores for the first draw. The [audit ledger](post-hoc/results/review/numeric_audit.csv) shows each comparison against draft v0.2. Original source IDs, time stamps and speaker aliases are preserved for scoring.

## Local editor

The tested environment is macOS on Apple silicon with Python 3.12. The independent scorer uses only the standard library. The editor needs additional local assets. For a **new** environment, run the following.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-de.txt
python -m pip install --target .venv/train-packages --no-deps numpy==2.3.5
python -m pip check
```

The default NumPy is 2.2.6 for librosa and Numba. The separate 2.3.5 layer is used for training and inference. The CLI selects it for the inference worker.

In the two Recut paths, `<local>` stands for the current user’s home directory.

| Component | Required location |
|---|---|
| Recut Türkçe | `<local>/Documents/ChatGPT/Sinema Kariyeri/Recut Türkçe/Kaynak/` with `motor/transkript.py` and `build/python/bin/python3.12` |
| Local MLX Whisper large-v3-turbo | `<local>/Library/Application Support/Recut Türkçe/Model/whisper-large-v3-turbo/` |
| [Turkish BERT, pinned](https://huggingface.co/dbmdz/bert-base-turkish-cased/tree/b6e1de16c983e0f2c70664591ea3f22810072608) | `data/raw/models/bert/` with config, vocabulary, tokenizer config and safetensors |
| [XLS-R 300M, pinned](https://huggingface.co/facebook/wav2vec2-xls-r-300m/tree/1a640f32ac3e39899438a2931f9924c02f080a54) | `data/raw/models/xlsr/` with config, preprocessor config and `pytorch_model.bin` |
| [Whisper small, pinned](https://huggingface.co/mlx-community/whisper-small-mlx/tree/45f3915923c7a79a5a5b5a7d909d39aeb0e5630e) | `data/raw/models/whisper-small/` for the alternative ASR experiment only |

The five verified v1 bundles are in `results/frozen/`. Load joblib files only from a trusted checkout. The example uses the same command as any other input. Replace the input and output paths as needed.

```sh
python -m podcast_cut_tr edit examples/tipik_ham.wav --out reproduction/example
```

The outputs are `kurgu.wav` (24-bit mono at the source sample rate), `kesimler.csv` (source times, word, mean score, reason and votes) and `calisma.json` (versions, timing, RTF, memory and hashes). The same destination filenames are replaced on subsequent runs. Three votes suffice. Gaps exceeding 300 ms between retained units are shortened toward 140 ms. Both settings are descriptive estimates from development edits. The renderer uses 10 ms joins shortened where necessary. The tool cannot isolate simultaneous voices from a single mix.

## Private research workflow

These commands document the verified development path. They require authorized source files, including the Premiere projects, autosaves and original and released WAVs in the per-episode directories under `data/raw/`. The expected names are in [episodes.yaml](configs/episodes.yaml) and [extract_premiere.py](scripts/extract_premiere.py). Recut also needs the local name library. Use a disposable working copy with the same assets and virtual environment. Several commands replace intermediate tables. The transcript adapter reuses complete local stage receipts.

### Timelines, transcription and units

```sh
source .venv/bin/activate
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1
export NUMBA_CACHE_DIR="$PWD/.venv/numba" OMP_NUM_THREADS=3 VECLIB_MAXIMUM_THREADS=4
python scripts/extract_premiere.py
python scripts/transcribe.py recut plain small
python scripts/test_units.py
python scripts/build_units.py
```

The original override experiment stopped at the low reversion count. The current task starts from `build_units.py`, which emits words and voiced regions with the test labels masked.

### Features and development

```sh
python scripts/dev_data.py
python scripts/features.py text_lex
python scripts/features.py audio_pros
python scripts/features.py text_bert
python scripts/features.py audio_ssl
python scripts/features.py check
export PYTHONPATH="$PWD/.venv/train-packages"
python -W error::RuntimeWarning scripts/train_eval.py
python scripts/verify_de.py --predictions
python scripts/score_dev.py
cmp results/dev/fold_choices.csv results/v1/dev/fold_choices.csv
cmp results/eval/dev/dev123/scores_dev.csv results/v1/eval/dev123/scores_dev.csv
```

The two comparisons check the archived v1 fold choices and development scores. The bounded v2 trial is archived in `results/v2/`. The freeze reads the two archived development summaries, uses the lower early-fusion rate and refits the selected version on MECRA 1–3.

### Freeze and test

To verify the **existing** release in place, run the following.

```sh
shasum -a 256 -c configs/frozen.sha256
PYTHONPATH="$PWD/.venv/train-packages:$PWD/scripts" python -B -c 'from freeze_dev import verify; print(verify()["version"])'
```

The original freeze used `python scripts/freeze_dev.py` in an unsealed development workspace. It refuses to overwrite a freeze. To reproduce the refit after the development checks, use only the disposable copy described above. Move its copies of the archived files aside, keeping the original repository intact.

```sh
review=$(mktemp -d)
mkdir "$review/old"
mv configs/frozen.json configs/frozen.sha256 results/frozen "$review/old/"
python scripts/freeze_dev.py
cmp configs/frozen.json "$review/old/frozen.json"
```

The held-out evaluation was executed once. The commands below record that historical run in its original, unopened workspace, with the `pre-test-freeze` tag, the v1 out-of-fold files under `results/v1/predictions/` and private inputs. The guard files are retained. Use `python3 -B scripts/reproduce.py test` on this checkout. It scores the saved decisions without reopening the holdout.

```sh
# Historical invocation only, before the test guards existed
for stage in prepare audio_pros bert small plain audio_ssl noise_pros noise_ssl; do
  PYTHONPATH="" python scripts/heldout_data.py "$stage"
done
python scripts/heldout_aux.py
python -W error::RuntimeWarning scripts/heldout_once.py
python scripts/heldout_score.py
```

The mono product uses the separate post-test estimate from `python scripts/deploy_pause.py`. It needs the three development timelines and their transcripts. The fitted classifier and its thresholds stay unchanged.

## Access, permissions and licensing

The speakers permitted project use and the three excerpts in [examples](examples/README.md). The raw episodes, complete transcripts, Premiere files and failure audio are private. Some tables contain aggregate vocabulary and speaker names. These data are not anonymous. Contact the author for access questions. No permission to reuse the recordings beyond the stated project scope is implied.

The [MIT License](LICENSE) covers the project code. Audio samples and derived data are excluded from the MIT license. Permission for those materials is limited to this project. Any other use requires separate permission.

The published deployment logs in `results/deploy/*/kesimler.csv` omit word and transcript fields. The original checksums in [validation.json](results/deploy/validation.json) refer to the full local exports, preserved privately as `kesimler_full.csv`. To derive the published logs, drop the word column and keep all other fields in their original order. The editor still writes full logs for local use.

Recut Türkçe predates this project and is not distributed. External models and software remain subject to their respective terms. See [third-party notes](THIRD_PARTY.md), [AI use](AI_USAGE.md) and the [draft](docs/report/REPORT-DRAFT.md). Earlier task briefs and implementation notes are preserved as working notes in Turkish. The current standalone product and publication inventory supersede historical packaging notes.
