# Independent review of report draft v0.2

21 December 2026 · Source revision `1aab00c` · Line numbers refer to [REPORT-DRAFT.md](report/REPORT-DRAFT.md). The report and the independent evaluator were read without edits. The scope is internal empirical claims and reproducibility. External vendor pages, literature, consent and authorship declarations require separate author verification.

**Verdict.** The primary held-out advantage over audio is reproducible. The interpretation about word meaning is stronger than the evidence. The operating point explains only a small part of the measured difference in the requested count-matched comparison. The dominant risk for interpreting the labels is partial removal of timed units. Keep the original endpoint. Label the following additional analyses **post-hoc**. No new model, production threshold or evaluation population was selected.

## 1. Major · §§6.2–6.3 and 7, lines 198, 214, 266–270 · Fusion mechanism

**Post-hoc control.** For each seed, count the scored units taken by frozen early. Take exactly that many of audio’s highest-scored units from the same 9,916. Resolve order by candidate ID. No tie straddled a cutoff. Early’s original decision set equals its own top K. Ranking uses no label values. The reference is consulted only to define the scored population and count errors. No cutoff is saved to the model.

| Seed | K | Early corrections/10 min | Audio at K | Early TP | Audio TP at K |
|---:|---:|---:|---:|---:|---:|
| 0 | 1,138 | 86.058 | 89.412 | 1,014 | 998 |
| 1 | 1,123 | 86.372 | 89.517 | 1,005 | 990 |
| 2 | 1,131 | 86.163 | 89.517 | 1,010 | 994 |
| 3 | 1,076 | 87.525 | 91.089 | 976 | 959 |
| 4 | 1,144 | 85.639 | 89.412 | 1,019 | 1,001 |

| Five-seed mean | Proposed | TP | FP | FN | Corrections/10 min |
|---|---:|---:|---:|---:|---:|
| Frozen early | 1,122.4 | 1,004.8 | 117.6 | 706.2 | 86.3513 |
| Frozen audio | 1,280.2 | 1,066.0 | 214.2 | 645.0 | 90.0619 |
| Audio at early’s count | 1,122.4 | 988.4 | 134.0 | 722.6 | 89.7894 |

The original difference is −3.7107. At equal counts the difference remains **−3.4381**. At fixed K, early recovers 16.4 more true cuts, producing 16.4 fewer false cuts and 16.4 fewer missed cuts per seed. That local ranking difference can coexist with similar global AUC (0.8820 and 0.8779). For frozen decisions, 96.6 fewer false cuts offset 61.2 more misses. The gross keep wins alone omit the cost of missed cuts. Almost all net wins come from one track (35.0 on Eren versus 0.4 on Semih).

Evidence: [seed rows](../post-hoc/results/review/equal_count.csv), [means](../post-hoc/results/review/mean_counts.csv), [disagreement counts](../evaluation/results/test/fusion_gain.csv), [method](../post-hoc/review_diagnostics.py). The matched CI below is conditional on fixed full-episode ranks. Each bootstrap draw reweights decisions and does not refit a cutoff.

**Development thresholds.** Means of five paired thresholds selected inside each outer training pair follow. The last row averages the five per-seed medians. Probabilities are model-specific, so the absolute threshold scale cannot identify aggressiveness.

| Left out | Early | Audio | Early − audio |
|---|---:|---:|---:|
| MECRA 1 | 0.4413 | 0.4015 | +0.0397 |
| MECRA 2 | 0.5603 | 0.6372 | −0.0769 |
| MECRA 3 | 0.2726 | 0.4865 | −0.2139 |
| Frozen medians | 0.4413 | 0.4865 | −0.0452 |

Source: [fold choices](../results/dev/fold_choices.csv) and [15 pairs plus medians](../post-hoc/results/review/thresholds.csv). Each median C and threshold was compared with the freeze.

**Correction.** Describe the observed tradeoff and report the count-matched comparison separately. Avoid causal language such as “meaningful-word veto”. A shuffle within unit type preserves transcription status, and “content” is the residual class after two short dictionaries. A +0.94 change in corrections under shuffling gives limited evidence about word identity in this setup. It cannot establish semantic irrelevance. See `scripts/robustness_dev.py:33–49`, `scripts/heldout_once.py:149–154` and `evaluation/error_breakdown.py:16–25,66–76`.

## 2. Major · §§3.2, 6.6 and 7, lines 81, 248–252, 264, 270 · What a “cut word” measures

**Post-hoc audit.** The report uses ≥1 s. The task also asks for >1 s. Ten exactly one-second units are scored and all ten are positive. At ≥1 s there are 489 raw units, 102 ambiguous and 109 inside content cuts, leaving 278 scored. Of these, 271 are positive (97.48%). At >1 s there are 261 positives among 268 (97.39%). Of the 278, 277 are words (196 normalized types) and one is an untranscribed region. Median duration is 1.26 s, P90 is 1.906 s, and the maximum is 3.34 s. Frequent words include *bu* (11), *bir* (8) and *çok* (7). The majority are on Eren’s track (234).

Only **27 of 271** positives were fully removed. The other 244 passed the half-duration rule with some source audio remaining. Of the longest overlapping removed spans, 244 were shorter than 5 s, 19 were 5–9 s, one was 9–10 s and seven were at least 10 s. The latter cross a boundary. Full containment is required by `scripts/build_units.py:54–78`. The two counts of 244 refer to different classifications. The median longest span was 1.04 s. Concentration just under 10 s does not explain the result.

In 198 of 270 positive long words, at least half the 10 ms frames fell below the original speaker-specific energy threshold. Median quiet fraction was 62.2%, versus 35.2% for shorter positive words. These are energy proxies. The editor may have removed silence contained in an ASR word interval while keeping the spoken word. An energy check cannot certify which phonemes survived.

| Post-hoc population | Units | Editor cuts | Early | Audio | Keep everything |
|---|---:|---:|---:|---:|---:|
| Full | 9,916 | 1,711 | 86.35 | 90.06 | 179.35 |
| Remove ≥1 s | 9,638 | 1,440 | 86.10 | 89.75 | 150.94 |
| Remove >1 s | 9,648 | 1,450 | 86.10 | 89.75 | 151.99 |

All rates retain the full raw-duration denominator and unchanged decisions. Evidence: [span counts](../post-hoc/results/review/long_spans.csv), [types and duration](../post-hoc/results/review/long_kinds.csv), [energy](../post-hoc/results/review/word_energy.csv), [subsets](../post-hoc/results/review/short_units.csv). The private check reconstructs every outcome from the original clip intervals and asserts agreement.

**Correction.** Use “positive timed units”. Define partial exclusion as strictly between zero and half removed. Report both the easy-unit sensitivity and the uncertainty about actual spoken-word removal. Avoid treating the decrease in unit errors as measured time saved or number of manual timeline operations.

## 3. Major · §§1, 4.2 and 5, lines 29–33, 128, 158–162 · Scope of the freeze and leakage checks

- `git show pre-test-freeze:configs/frozen.json`, the working file, the sidecar and [the opening record](../results/test/opened.json) agree on SHA-256 `f4d0a38442e6d7e204b6b200b137a0038bc1e7ba8ffc50b4cb39f51bfee5ebcf`. Tag target `dbd2af59f01cb1e67b6176879f28f6949dce1fa5`. An isolated development replay reproduced the fold choices, configuration digest and manifest. The freeze commit records bundle hashes. The actual five joblib files enter Git with the reproduction package.
- `scripts/dev_data.py:56–83` stops before the test suffix. `scripts/train_eval.py:51–75,131–186` fits scaling and PCA on training masks and selects C and cutoffs from the inner scores. The late stack uses out-of-fold base predictions and its own training rows for its cutoff. `scripts/v2_core.py:61–80,94–120` and `scripts/freeze_dev.py:44–95` restrict version choice, refit and medians to the three development episodes. I found no MECRA 4 path into learned PCA, C or decision thresholds.
- The original package contains early, audio and text. `scripts/heldout_aux.py:32–66` separately derives late, ablations and the duration rule from dev. [Auxiliary settings](../results/test/auxiliary.json) were bound to the opening record, outside the initial tagged freeze. The tagged file still calls the combined system practical. The standalone vote came later. I found no tagged registration of every success criterion in lines 29–33. Hash consistency verifies the recorded artifacts. It cannot prove that no one previously inspected data.
- `scripts/heldout_data.py:31–57` uses unlabelled test audio to determine its local energy threshold, as in deployment. `scripts/deploy_pause.py:46–62` explicitly pools MECRA 1–3. The [2,235 pause samples](../results/deploy/pause_samples.csv) reproduce 140 ms at P50 and 300 ms at P90. This descriptive estimate and the vote are post-test product choices. No MECRA 4 contribution to either percentile was found.
- `scripts/heldout_once.py:149–154` uses reference eligibility to define the shuffle pool. The clean predictions do not depend on it. The shuffling experiment is conditional on the evaluation mask. The demos explicitly use test labels and predictions, as detailed below.
- `evaluation/check_leakage.py:37–73` checks column names, episode splits and threshold constancy. It cannot inspect provenance or rule out proxies. `scripts/features.py:44–65` uses a 30 s lookback for selecting words, and ASR defines the candidate windows for every modality. No continuous timing column enters the text matrix.

**Correction.** Separate the pre-test parameters, auxiliary materialization, later product vote and diagnostic choices. Document the split audit as code review plus executable checks. Describe “audio only” as an audio classifier conditional on the shared ASR segmentation.

## 4. Major · §§5–6.2, lines 159, 184–196 · Confidence intervals

`evaluation/score.py:207–247` draws one list of source windows per repetition. It uses the same IDs and sampled seconds for every run, including empty windows and the short final window. The CLI’s default contrasts in this experiment are against Cutback. The quoted fusion interval comes from the additional paired computation in `post-hoc/tables.py:45–51,88–103`. It averages error counts by window over seeds before taking percentiles. Averaging per-seed CI endpoints would give a different estimand.

| Post-hoc sensitivity | Windows | Early − audio | 95% paired CI | Matched-count CI |
|---|---:|---:|---:|---:|
| 60 s | 96 | −3.711 | [−6.813, −0.713] | [−6.063, −0.875] |
| 180 s | 32 | −3.711 | [−7.000, −0.625] | [−6.083, −0.563] |
| 300 s | 20 | −3.711 | [−7.360, −0.132] | [−6.079, −0.940] |

[Independent reconstruction](../post-hoc/results/review/sensitivity.csv) uses 2,000 draws, seed 0, order indices 49 and 1,949 and the same raw duration. The upper bound approaches zero with 300 s windows. **Correction.** State that the interval conditions on these trained models and this episode. It does not cover generalization across speakers, recordings or future model fits.

## 5. Major · §§3.4, 6.4 and 6.6, lines 98, 218–228, 255 · Alignment and demonstration selection

The [POSER audit](../results/deploy/sequence_audit.csv) favors the edited sequences at correlations 0.844585 and 0.801519, well above the unedited alternatives. Their RMS envelopes align at +40 ms. `scripts/deploy_score.py:16–36` labels from XML source positions. A publication offset alone need not shift any label. A wrong project version, local timing drift, mic bleed or a gain difference where both mics are active could change the assigned reference.

**Post-hoc stress test.** Holding predictions and original speaker assignments fixed, shift each ASR interval relative to project time and recompute eligibility. These are hypothetical errors. The measured lag is not a correction to apply.

| Episode | −40 ms | Original | +40 ms |
|---|---:|---:|---:|
| MECRA 4 mono | 84.38 | 82.07 | 81.97 |
| POSER 0 | 54.56 | 55.55 | 58.52 |
| POSER 2+1 bonus | 50.39 | 51.97 | 52.50 |

[Counts](../post-hoc/results/review/alignment.csv) show that the eligible set changes. No retained binary label flipped directly in these shifts. For POSER 0 at +40 ms, 24 units drop out and 21 enter. The rows show sensitivity, not uncertainty bounds.

`scripts/deploy_demo.py:46–101` searches for a scored false cut with verified simultaneous speech, level and surviving-duration constraints. The typical 60 s window was selected for closeness to the observed error rate among sufficiently populated windows with a predicted cut, away from the failure. It has 12 errors in 147 units. The other passage has only two in 99. The chosen failure is one specific error where both tracks were preserved for 250 ms. The earlier two-microphone demos in `post-hoc/demo.py` concern the secondary combined system.

**Correction.** Label both demos as outcome-selected. Give links and the exact failure time from [demo.csv](../results/deploy/demo.csv). Only the typical excerpt has publication permission. Provide the other example privately if separately authorized. Explain that a single-channel cut can remove both voices and that duration similarity measures neither intelligibility nor edit quality.

## 6. Minor · §§3 and 6 · Numerical corrections

[The audit ledger](../post-hoc/results/review/numeric_audit.csv) contains 227 checks of reported values and protocol constants. Seven flags represent six distinct display issues. Recompute directly from the original counts or full-precision score before rounding once. The nine scorer tests passed and all four privately regenerated error-analysis CSVs matched the originals byte for byte.

| Draft lines | Value in draft | Recomputed | Recommended display |
|---|---:|---:|---:|
| 17, 197 · approximate early precision | about 89% | 89.52245% | 89.5% or about 90% |
| 74 · POSER 0 published minutes | 26.0 | 25.9496 | 25.9 |
| 188 · early without BERT | 90.2 | 90.145806 | 90.1 |
| 221 · POSER 0 corrections | 55.6 | 55.548249 | 55.5 |
| 222 · POSER bonus CI upper bound | 73.9 | 73.846154 | 73.8 |
| 247 · precision for 0.5–1 s | 93.3% | 93.248175% | 93.2% |

The last value uses TP and FP before the CSV’s intermediate four-decimal rounding. The approximate 89% is a presentation issue. No discrepancy here reverses the comparison. The original §6.2 estimates, including all five displayed confidence intervals, reproduce at source precision.

## 7. Rubric and release checks

| Severity | Draft section and evidence | Recommended change |
|---|---|---|
| Blocker | Front matter and §3.5, lines 7–9 and 102 still contain author TODOs. §8:277–281 points to ignored predictions and private transcripts. The scorer is public but Recut and the encoders are external. | Complete the author disclosure and final URL only after the owner’s decision. Use the new README commands and distinguish public scoring from private reconstruction. |
| Major | §§1, 4.2, 6.1–2. `results/dev/rule_dur.csv:2–4` has zero thresholds on all folds. `scripts/train_eval.py:80–92` tests only short and quiet units. The filler rule is worse than keeping everything. | Display the keep-all row explicitly. Explain the collapsed rule and avoid claiming superiority to all reasonable simple baselines. No new rule should be selected on this holdout. |
| Major | §§3.3, 6.2–3. Audio, text and the two encoder ablations are present. Text makes almost no edits. Missing text is a fallback on unchanged ASR-derived units. Contradictory input is approximated by within-kind shuffling. | Describe these conditions narrowly. Noise changes window features while segmentation and text stay fixed. Avoid an end-to-end ASR failure or safety claim. Include the negative ablations and the noisy miss count. |
| Minor | §§3.3, 4.4 and 6.5. `scripts/features.py:18–21,86–111` computes silent ratios. `podcast_cut_tr/__main__.py` implements voting. `results/deploy/*/calisma.json` records per-worker RSS and separate macOS footprint. | Correct “voiced ratio”, distinguish 48 kHz recordings from 16 kHz model input, and attribute the vote to the CLI. Specify process RSS rather than total unified memory. |
| Major | §§6.6–7. Error analysis and a typical and failure pair exist. No independent listening study, and a failed unit does not imply the whole clip failed. | Include both demo selection rules, the observed problem, and the limits on interpreting errors as labor saved. |
| Minor | §8:276. The pinned encoder revisions are in `docs/DEV-DE.md` and the new README. The previous third-party notes cover the small ASR pin. | Cite the exact model revisions and mention the inference-only NumPy layer. |

### Public file audit

Read-only checks use `python3 -B scripts/check_public.py` on the Git index. The scan checks file extensions, an exact JSONL field allowlist, numeric compressed decision records, private-file paths and common credential patterns. The models were checked against the original manifest. A pattern scan cannot guarantee absence of every secret.

```text
git ls-files: 735 paths
allowed WAVs: examples/tipik_eren.wav, examples/tipik_ham.wav, examples/tipik_urun.wav
counts: {'model': 5, 'numeric_predictions': 288, 'packed_decisions': 43, 'permitted_wav': 3, 'text_free_rows': 58769, 'unit_tables': 5}
other media / Premiere / private lists / credential matches: 0
JSONL schema violations: 0
```

The [artifact inventory](../post-hoc/results/review/artifacts.csv) lists individual byte sizes and hashes. All five frozen bundles are below 50 MB. The authorized WAVs are each at most 60 s. The two private listening and vocabulary lists are ignored. Existing tracked cut logs (`results/deploy/*/kesimler.csv`) include individual words and timing, some historical logs contain local paths, and tables expose speaker names. These are residual privacy considerations before any public release. No license, upload, public visibility change or submission tag was authorized.

## Priorities for the author

1. Fix the reproducibility instructions and resolve the URL, submission identifier and prior-work TODOs before submission.
2. Narrow the fusion claim and include the matched-count result as post-hoc evidence.
3. Explain the partial-cut rule, long-word artifact and unchanged-denominator sensitivity.
4. Separate what the freeze covered from later auxiliary, vote, pause and demo choices.
5. Identify the paired seed-mean CI method and its single-episode scope.
6. Put the keep-all baseline beside the degenerate duration rule and explain the control limitations.
7. Report alignment uncertainty and identify both outcome-selected demonstrations.
8. Correct the six display issues and the feature and memory descriptions.
9. Review residual word-level disclosures and licensing before any release.
