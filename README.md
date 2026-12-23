# Auto-Cut

YZM5110 Multimodal Learning, practical project by Eren Kahraman. The [report](docs/report/Kahraman_YZM5110_Practical.pdf) explains the design, the evaluation and the limitations.

This project turns a mixed WAV or synchronized microphone WAVs into an edited mono WAV. It uses a Turkish transcript and speech features to estimate which words and untranscribed voiced regions an editor would remove. A separate rule shortens internal pauses. The editor runs locally and requires no Cutback input.

The training examples come from the source intervals that survived in an editor’s Premiere timelines. MECRA 1–3 supply the development folds. MECRA 4 is the held-out episode. The main classifier, **early**, combines XLS-R speech representations, prosody, Turkish BERT and lexical features. Its encoders are fixed. Scaling, PCA and logistic regression are fitted on training episodes.

The main experiment scores separate microphones. The original deployment test uses one mix. The post-test editor also accepts separate microphones and combines five frozen decisions per input. These are different evaluations. You can verify the held-out table without the audio, encoders or Recut Türkçe. Five [authorized audio files](examples/README.md) illustrate two short passages of source material. The [independent review](docs/CODEX-REVIEW.md) documents limitations and post-hoc checks.

## Held-out MECRA 4 results

Corrections per 10 minutes equal 600 times the number of false and missed cuts divided by the raw duration in seconds. Lower is better. Of 13,940 units, 9,916 were scored. **Early** reduced the correction rate by 3.71 relative to audio alone. The paired 95% interval was [−7.00, −0.625]. It quantifies variation across windows within a single episode.

| System | Report §6.2 | Recomputed rate | 95% interval |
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

Rates average the per-seed errors over seeds 0–4. Fixed rules have one row. The confidence intervals use 2,000 paired draws of 180-second source windows, with a shorter last window. The separate [deployment report](results/deploy/README.md) includes the post-hoc mono mix and POSER. On the two POSER recordings the tool is not clearly better than cutting nothing (55.5 versus 62.2 and 52.0 versus 60.2 corrections per 10 minutes, both paired intervals include zero). With the speech protection rule, which was added later and is on by default, the MECRA 4 mix needs 89.4 corrections per 10 minutes instead of 82.1, and less kept speech is removed (report §6.9). The surviving MECRA 4 Cutback timeline may already contain manual edits. Cutback and the secondary `cutback+early` comparison are excluded from the primary claim.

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

The figures and the later post-hoc analyses have their own scripts. Some of them rewrite tracked result files, so use a separate copy of the repository. The first needs Matplotlib and NumPy. The next three need only the standard library. `external_check.py` downloads five openly licensed shows and needs the local editor below. `speech_protection.py` needs the private timelines.

```sh
python3 -B docs/report/make_figures.py
python3 -B post-hoc/duration_baseline.py
python3 -B post-hoc/deployment_baseline.py
python3 -B post-hoc/robustness_table.py
.venv/bin/python -B post-hoc/external_check.py ../auto-cut-external/run-protected
python3 -B post-hoc/speech_protection.py
```

The public inputs support decision-level scoring. Author-only transcript analyses include word classes, token lists, track energy and the editor’s exact source clip boundaries. Public users cannot reconstruct these from the text-free rows. Only the test decision vectors for all 100 shuffles are distributed, along with scores for the first draw. The [audit ledger](post-hoc/results/review/numeric_audit.csv) shows each comparison against draft v0.2. Original source IDs, time stamps and speaker aliases are preserved for scoring.

## Report tables and figures

Every number in the report comes from a saved file. "Public" commands run on this repository alone. "Private" commands also need the recordings, transcripts or Premiere projects, so only their saved output can be checked here. Commands run from the repository root. `reproduce.py` and `review_diagnostics.py` write to `reproduction/`. The other public commands overwrite or check the saved file.

| Report item | Saved file | Command | Inputs |
|---|---|---|---|
| §2.1 Cutback on MECRA 2, §6.1 Cutback comparison | [comparison.csv](results/eval/dev/comparison.csv), [impact.csv](results/eval/dev/impact.csv) | `scripts/score_dev.py` | Private |
| §4.2 pause rule | [pause.json](configs/pause.json) | `scripts/deploy_pause.py` | Private |
| §6.1 development table | [scores_dev.csv](results/eval/dev/dev123/scores_dev.csv) | `scripts/reproduce.py dev` | Public |
| §6.2 held-out table, `early` versus `audio` | [test.csv](post-hoc/results/test.csv), [paired.csv](post-hoc/results/paired.csv) | `scripts/reproduce.py test` | Public |
| §6.2 duration rule | [duration_baseline.csv](post-hoc/results/duration_baseline.csv) | `post-hoc/duration_baseline.py` | Public |
| §6.2 equal cut counts and window sizes, §6.6 without long units | [review/](post-hoc/results/review) | `post-hoc/review_diagnostics.py` | Public |
| §6.3 robustness table | [conditions.csv](post-hoc/results/conditions.csv) | `post-hoc/robustness_table.py` | Public |
| §6.4 tool scores | [summary.csv](results/deploy/summary.csv) | `scripts/reproduce.py mecra4`, `poser0`, `poser2bonus` | Public |
| §6.4 comparison with cutting nothing | [deployment_baseline.csv](post-hoc/results/deployment_baseline.csv) | `post-hoc/deployment_baseline.py` | Public |
| §6.4 output length and pauses | [summary.csv](results/deploy/summary.csv), [pauses.csv](results/deploy/pauses.csv) | `scripts/deploy_score.py` | Private |
| §6.4 timing shift, §6.6 quiet frames | [alignment.csv](post-hoc/results/review/alignment.csv), [word_energy.csv](post-hoc/results/review/word_energy.csv) | `post-hoc/review_alignment.py` | Private |
| §6.5 resources | [resources.csv](post-hoc/results/resources.csv), [first_run.json](results/deploy/first_run.json) | `post-hoc/resources.py`, `scripts/measure_first_edit.py` | Measured on the author's Mac |
| §6.6 error table | [error_breakdown.csv](evaluation/results/test/error_breakdown.csv), [fusion_gain.csv](evaluation/results/test/fusion_gain.csv) | `evaluation/error_breakdown.py` | Private |
| §6.7 listening example | [listening_example.csv](post-hoc/results/listening_example.csv) | `post-hoc/listening_example.py` | Public, needs NumPy and SoundFile |
| §6.7 degraded input | [noisy_result.csv](examples/noisy_result.csv) | `examples/add_noise.py`, then the [local editor](#local-editor) | Public, needs a Mac |
| §6.8 cut density and microphones | [density.csv](results/deploy/density.csv), [multitrack.csv](results/deploy/multitrack.csv) | `scripts/product_settings.py` | Private |
| §6.8 noise warning | [noise_estimate.csv](results/deploy/noise_estimate.csv) | `scripts/product_noise.py` | Private |
| §6.9 independent recordings | [without](post-hoc/results/external_summary.csv) and [with protection](post-hoc/results/external_summary_protected.csv) | `post-hoc/external_check.py` | Public downloads, needs a Mac |
| §6.9 speech protection | [speech_protection.csv](post-hoc/results/speech_protection.csv) | `post-hoc/speech_protection.py` | Private |
| Figures 1–4 | [figures/](docs/report/figures) | `docs/report/make_figures.py` | Public, needs Matplotlib and NumPy |
| Figure 5 | [app.png](docs/app.png) | Screenshot of `python -m autocut app` | None |

## Local editor

The post-test editor runs on Apple silicon. This build was tested with arm64 Python 3.12 on macOS 27. From a trusted copy of this revision with Python 3.12 on the PATH, run these commands. The first command creates a local virtual environment and installs the pinned dependencies. The second renders the bundled example. No separate Recut installation is required.

```sh
sh scripts/setup_app.sh
.venv/bin/python -m autocut edit examples/tipik_ham.wav --out reproduction/output
.venv/bin/python -m autocut app
```

You can also double-click [Auto-Cut.command](Auto-Cut.command) after setup. Keep Terminal open while editing. Open the automatically launched tab, drop one WAV or synchronized microphone WAVs, choose a density and press **Edit**. **Try a sample** loads the included sample. Listen to the result and download the WAV, CSV and run log before closing the server with Control-C. The server binds only to `127.0.0.1` on a random port. It uses a temporary local workspace. Only model files are fetched over the network during editing. Audio and transcripts stay on the Mac.

![Auto-Cut WAV editor](docs/app.png)

### Installation and first run

A [cold start](results/deploy/first_run.json) on the test Mac took **117 seconds** from setup to the first WAV. Package installation took 38 seconds. Downloading the weights and editing the 60-second example took a further 79 seconds. A [separate empty-cache download](results/deploy/model_download.json) took 44 seconds for 3.33 GB of models. The environment used 1.54 GB. Allow at least 6 GB free for installation and the example, plus work space for recordings and outputs. Longer episodes, separate microphones, machine speed and network throughput affect both time and disk use. These timings exclude obtaining Python and the project. To repeat the cold benchmark in a fresh disposable checkout, use `PIP_NO_CACHE_DIR=1 python3.12 scripts/measure_first_edit.py`. The script refuses an existing environment or data directory.

The first non-silent edit downloads [pinned model files](configs/product_models.json) into `data/raw/models/`. The editor verifies SHA-256 digests before use and resumes unfinished downloads. For a previously downloaded copy of the pinned MLX model, pass `--asr-model MODEL_DIR` to either command. The directory must contain the matching `weights.safetensors` and `config.json`. Cached encoders are still needed. Set `HF_HUB_OFFLINE=1` to require all weights locally.

The package imports [Recut Türkçe](autocut/asr/SOURCE.md) in a worker using the editor’s own Python. MLX Whisper 0.4.3 and its [dependency versions](requirements-asr.txt) are isolated under `.venv/asr-packages`. The frozen extractor keeps its NumPy 2.2.6 runtime and classifier inference uses 2.3.5. The [equivalence check](results/deploy/asr_equivalence.csv) matched the legacy example export and archived MECRA 4 mix export byte for byte. The five frozen v1 bundles remain in `results/frozen/`.

### Editing options

```sh
.venv/bin/python -m autocut edit mic1.wav mic2.wav --density normal --stems --out reproduction/output
```

The [density settings](results/deploy/density.csv) require 4 of 5 votes for `conservative`, 3 for `normal` (default) and 2 for `aggressive`. The per-model thresholds are frozen. The editor shortens internal gaps over 300 ms toward 140 ms and uses 10 ms crossfades where possible. It writes `edited.wav` (24-bit mono), `cuts.csv` (times, word, score, reason and votes) and `run.json` (versions, warnings, timing, memory and hashes). Use a separate output directory for each run. The CSV and optional `--audit` directory contain private material.

Auto-Cut applies a post-hoc speech protection rule chosen on MECRA 1–3. It keeps untranscribed voiced regions longer than 1.04 seconds and protects voiced portions of words marked for cutting when at least half the word is quiet. Protection runs independently on each microphone before combining decisions. `run.json` records the settings and protected seconds per microphone. Use `--no-protect` to reproduce the previous edit behavior.

`examples/tipik_urun.wav` and `results/deploy/` were recorded before the speech protection rule. Use `--no-protect` for the earlier behaviour. The excerpt `tipik_urun.wav` was cut from the full-episode render, so editing the single minute gives a slightly different result. `examples/listening_tool.wav` was recorded with the rule on.

Multiple microphones must start together, use the same sample rate and differ by at most 0.5 s. Short tails are zero-padded. Each microphone is transcribed and classified independently. A retained unit or an unassigned active 10 ms frame on any microphone vetoes a cut. The mixed timeline receives one pause pass, then one set of joins for the equal-gain mix and all optional `edited_<track>.wav` files, numbered from 1 in input order. The tool does not align unsynchronized recordings.

The [post-hoc microphone comparison](results/deploy/multitrack.csv) uses exactly the same scored mono units in both rows. A positive prediction requires at least half of that unit's frames to be covered by common classifier cuts. Pause edits and crossfades are excluded from classification and included in output duration. MECRA 4 needed more corrections with two microphones. No model selection followed this comparison.

The [noise warning](results/deploy/noise_estimate.csv) compares the loudest and quietest deciles of 20 ms frame powers within one-second blocks at the input rate. The median block contrast is a proxy for speech against the background. Silence has no estimate. The [threshold](configs/noise.json) is the midpoint between the lowest original contrast and the highest noisy contrast in development. It uses the six MECRA 1–3 microphones, two POSER recordings and the seeded 10 dB development windows. The warning never changes decisions. POSER is included in this descriptive product setting. Clean single-device recordings can fall near or below the threshold and trigger a false warning.

### Product checks

```sh
PCT_AUDIO_TESTS=1 .venv/bin/python -B -m unittest autocut.test_edit autocut.test_product autocut.test_web
```

The following post-hoc measurements require private inputs, including original WAVs, historical ASR receipts, the frozen five-vote logs and the original development PCM and unit order. Run from the repository root. The multitrack command expects the output folder from editing the two synchronized MECRA 4 originals with normal density. The equivalence command expects the old example worker’s `asr.json` and `words.json` plus the archived mixed export.

```sh
.venv/bin/python scripts/check_embedded_asr.py --example-reference reproduction/product/old-tipik --work reproduction/fresh-asr
.venv/bin/python scripts/product_noise.py
.venv/bin/python scripts/product_settings.py
.venv/bin/python scripts/product_settings.py --multi reproduction/product/multimix
```

## Private research workflow

These commands document the verified development path. They require authorized source files, including the Premiere projects, autosaves and original and released WAVs in the per-episode directories under `data/raw/`. The expected names are in [episodes.yaml](configs/episodes.yaml) and [extract_premiere.py](scripts/extract_premiere.py). The historical research workflow still requires the external Recut installation, the local name library, the pinned small Whisper model described in THIRD_PARTY.md, and the BERT and XLS-R files from the product cache. Use a disposable working copy with the same assets and virtual environment. Several commands replace intermediate tables. The transcript adapter reuses complete local stage receipts.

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

The speakers permitted project use and the excerpts in [examples](examples/README.md). The raw episodes, complete transcripts, Premiere files and failure audio are private. Some tables contain aggregate vocabulary and speaker names. These data are not anonymous. Contact the author for access questions. No permission to reuse the recordings beyond the stated project scope is implied.

The [MIT License](LICENSE) covers the project code. Audio samples and derived data are excluded from the MIT license. Permission for those materials is limited to this project. Any other use requires separate permission.

Earlier runs were recorded under the package name `podcast_cut_tr` and used Turkish output filenames. The published deployment logs in `results/deploy/*/kesimler.csv` omit word and transcript fields. The original checksums in [validation.json](results/deploy/validation.json) refer to the full local exports, preserved privately as `kesimler_full.csv`. To derive the published logs, drop the word column and keep all other fields in their original order. The editor still writes full logs for local use.

Recut Türkçe predates this project. Its [embedded engine](autocut/asr/SOURCE.md) is covered by the project code license. External models and software remain subject to their respective terms. See [third-party notes](THIRD_PARTY.md), [AI use](AI_USAGE.md) and the [report](docs/report/Kahraman_YZM5110_Practical.pdf). Earlier task briefs and implementation notes are preserved as working notes in Turkish. The current standalone product and publication inventory supersede historical packaging notes.
