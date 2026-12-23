---
title: "Learning an Editor's Cuts: Audio–Transcript Fusion for Automatic Editing of Turkish Conversational Podcasts"
author: "Eren Kahraman · YZM5110 Multimodal Learning · Practical Project"
date: "23 December 2026"
---


**Repository:** <https://github.com/yasarkasa/auto-cut> · **Submitted version:** tag `submission` · **Pre-test freeze:** commit `dbd2af5`, tag `pre-test-freeze`

---

## Abstract

Editing a 30–90 minute conversational podcast by hand is slow. Commercial tools remove silences and filler words automatically, but the editor still has to make many short cuts: hesitations, false starts, repeated words and tempo tightening. This project builds a local tool that takes a single Turkish audio file and returns a fully edited WAV. It does not need a review step from the user. The core is a classifier that decides, for every transcribed word and every untranscribed voiced region, whether an editor would cut it. The classifier is trained on the editor's own past decisions, which we recover from three published episodes and their Adobe Premiere projects; a fourth episode is held out for testing. The classifier fuses frozen self-supervised speech features (XLS-R), prosodic features, and frozen Turkish BERT features of the transcript produced by the author's earlier tool, Recut Türkçe.

On a held-out episode, frozen and committed before testing, the fused model leaves 86.4 corrections per 10 minutes, against 179.3 for doing nothing and 143.3 for a simple duration rule added after the test. It catches about 59% of the editor's short cuts, and 89.5% of the cuts it proposes match the editor's. Early fusion is better than audio alone by 3.7 corrections per 10 minutes, with a paired 95% CI of [−7.0, −0.6]. The gain is small. The fused model cuts less and makes far fewer wrong cuts, but a post-hoc comparison at an equal number of cuts keeps most of the gain (−3.4), so it is not only a different operating point. Shuffling the transcript between units of the same kind changes the result by less than one correction per 10 minutes, so we find no evidence that the gain depends on the identity of individual words. Performance collapses under 10 dB noise. The gain does not clearly carry over to a different show: on two unseen single-microphone episodes, the tool leaves 55.5 and 52.0 corrections per 10 minutes, against 62.2 and 60.2 for doing nothing, and both paired intervals include zero. A later run on five independent shows revealed that the tool also deleted speech that should stay. A protection rule added after the test cuts this by about a quarter to a half on our recordings, but on the MECRA 4 mix the corrections of the full tool rise from 82.1 to 89.4 per 10 minutes.

---

## 1. Problem, intended use and success criteria

**User.** A person who records spoken conversations (podcast, interview) and either cannot edit or does not want to. Their input is one audio file of any length. Their desired output is a listenable, edited file, with no editing interface and no approval step. The author is such a user: the author edits two Turkish film podcasts (MECRA, POSER) and spends a large part of each episode on short manual cuts.

**Information available at use time.** Only the audio. No transcript, no speaker labels, and in general no separate microphone per speaker. Training data has more than this: separate microphone tracks and the editor's final timeline (§3). We make this difference explicit in §3.4 and test it in §6.4.

**Scope.** The tool removes and shortens. It never synthesizes speech, reorders material, or makes long content decisions (cuts ≥ 10 s, such as dropping a whole digression). Those content decisions are excluded from training and scoring. This is a limit of the learning target, not a guarantee of the software: the pause rule can shorten a silence that is longer than 10 s.

**Success criteria.** The measure in criterion 1 was defined before the test (`docs/CODEX-GOREV-2.md` in the tag `pre-test-freeze`). That tag does not contain the pass conditions as they are worded below, so they should not be read as pre-registered.

1. *Primary:* editor corrections left per 10 minutes of raw audio, `(wrong cuts + missed cuts) × 600 / raw seconds`, over words and voiced regions outside long content cuts. Lower is better. The system must beat doing nothing and a defensible rule baseline.
2. *Multimodal:* the fused model must beat the best unimodal model on the held-out episode (paired bootstrap CI below zero).
3. *Practical:* run locally on a laptop faster than real time, with no paid service.

---

## 2. Closest alternatives and novelty

### 2.1 Comparison

| Alternative | What it does | What it leaves open for this user |
|--------------------|------------------------------------|--------------------------------------------|
| Cutback (Premiere plug-in) [1] | Removes silence, filler words and retakes. The user selects the spoken language; the author used it on the Turkish recordings of this project. | Runs inside Premiere, so the user still needs an editor. On the one episode where its original output survives (MECRA 2), Cutback had removed 316 of the 820 units the editor cut and left the other 504 to the editor [[results/eval/dev/mecra2/scores_dev.csv: cutback 316 + 504]]. |
| Cleanvoice [2] | API returns edited audio. Lists Turkish for filler removal. | Fixed cleaning categories. The cited pages describe no learning of an individual editor's tempo and give no accuracy figure for Turkish. |
| Audo [3] | Retake rule (≥ 60% ordered word match within 30 s, keep the last take). Repeated-sentence matching listed for Turkish. | Rule-based. The cited pages do not say whether Turkish has a filler list. Removed cuts are reviewed in a text editor. |
| Descript "Edit for Clarity" [4] | One-click removal of fillers and rambling. | Language support not stated on the feature page. Text-driven editing UI. |
| Pixel+ Auto-Cut [5] | Turkish auto-cut for video, ≤ 15 min, MP4. | Video only, length limit. |
| DiloCut [6] | LLM reads a Turkish transcript and keeps or drops segments. Shows the model the user's recent corrections. Outputs an NLE timeline. | Text-only decisions; the author states it does not hear tone. Adapts through prompts, not by training on past timelines. Not aimed at long multi-speaker podcasts, and no finished audio. |
| Dollop [16] | Derives style rules (pacing, pauses, structure) from published videos or from a raw and finished pair. | For video. The page describes no word-level classifier and reports no evaluation of the cuts. |
| Podcast-Cleanup-LLM [17] | Open-source clean-up of synchronized podcast tracks: silence detection, local transcription, and an LLM that marks disfluencies. | The LLM decides from the text. It is not fitted to one editor's decisions. |
| TalkLess (UIST 2025) [7] | LLM-based extractive and abstractive shortening, with a speech editing model. | English, user in the loop, and it can synthesize speech. |
| RoughCut-Bench [8] | Benchmark for speech rough cuts from ASR transcripts. | Transcript only. The authors note prosody is not used. |
| AVC-FillerNet [9]; Romana et al. [10]; StuD [11]; Ferreira et al. [12] | Detect fillers and disfluencies, sometimes fusing audio and ASR text. | Detection of event classes, not an editor's keep/cut policy. English or stuttering data. Mixed evidence that text helps [12]. |

### 2.2 Novelty statement

1. **Unresolved problem.** Most tools apply fixed categories (silence, filler, retake) or text-only judgement. Two adapt to a user: DiloCut shows its language model recent corrections, and Dollop derives style rules from finished videos. In the alternatives we checked, we found none that trains keep/cut decisions for Turkish conversation from an editor's aligned timelines, and none that reports how many corrections remain on a held-out episode.
2. **What this project develops.** (a) A way to recover word-level supervision from an editor's existing Premiere projects, with no manual labelling. The final timelines are verified against the published audio. (b) A per-word keep/cut classifier that fuses frozen speech and transcript representations. (c) Auto-Cut, a local application that turns one recording, or one recording per microphone, into an edited WAV.
3. **Why multimodal.** Whether a word is cut depends both on how it is said (hesitation, lengthening, pause context) and on what it is ("eee", "hani", a repeated word). Filler detection literature reports that audio and ASR evidence can complement each other [9–11], but also that text can fail to help [12]. We therefore test this rather than assume it.
4. **Test.** Fused versus audio-only versus text-only on a held-out episode, with ablations that remove each encoder, and text-missing, ASR-degraded and text-shuffled conditions (§5–6).

We do not claim to be the first Turkish auto-editor, the first tool that adapts to an editor, or the first audio–text filler detector. We read the documentation of these products and did not run them on our data, except Cutback. We also did not compare a model of this editor with a general model, so we cannot say how much personalisation itself contributes.

---

## 3. Modalities, data, access and ethics

### 3.1 Recordings

| Episode | Show | Raw | Published | Microphones | Role |
|---|---|---|---|---|---|
| MECRA 1 | MECRA | 40.3 min | 30.3 min | 2 (one per speaker) | train / dev |
| MECRA 2 | MECRA | 52.3 min | 38.0 min | 2 | train / dev |
| MECRA 3 | MECRA | 51.3 min | 26.5 min | 2 | train / dev |
| MECRA 4 | MECRA | 95.4 min | 52.0 min | 2 | **held-out test** |
| POSER 0 | POSER | 30.2 min | 25.9 min | 1 recorder | deployment test |
| POSER 2+1 bonus | POSER | 37.9 min | 33.0 min | 1 recorder | deployment test |

Both speakers consented to use of the recordings in this project and to short excerpts in the public repository. The full recordings are not published. The public excerpts are two passages from MECRA 4 (`examples/`): 60 seconds (source 78:56–79:56) as raw audio, the editor's edit and the tool's output, and 14.6 seconds of the author's own speech (source 18:55.8–19:10.4) as raw audio and the tool's output.

**Risk of automatic cuts.** The tool edits what people said and has no review step. A cut can remove a hedge, a negation or a short reply, and so change the meaning or tone of a statement. We did not measure how often this happens. The original recording is never overwritten and every cut is listed with its time and score, so an edit can be checked. A person who is recorded should know that the recording will be cut automatically, and sensitive material should be listened to before it is published.

### 3.2 Labels from the editor's timelines

Premiere `.prproj` files (gzip XML) store each clip's source in and out points. For each episode we rebuilt every candidate sequence from the source tracks and correlated it with the published audio. The final sequences match with RMS envelope correlation ≥ 0.999 and zero lag for MECRA [[results/data/final_sequence_check.csv]], and 0.80–0.84 for POSER [[results/deploy/sequence_audit.csv]]. A unit is labelled *cut* if at least 50% of its duration is removed in the final timeline, *kept* if none of it is removed, and *ambiguous* (excluded) if strictly between 0% and 50% is removed. Units fully inside a removed span ≥ 10 s are excluded as content decisions. A *cut* label therefore means a timed unit was mostly removed, not necessarily that the spoken word was removed: the editor may remove silence inside an ASR word interval and keep the word itself (§6.6).

The labels encode one editor's policy, including tempo tightening, not a linguistic definition of disfluency. The author confirmed that some short cuts are for tempo.

**Finding that changed the task.** Our first plan was to predict which Cutback cuts the editor reverts. Only 4, 4 and 0 cuts were reverted in MECRA 1–3 [[results/data/candidate_stats.csv]], so we reformulated the task (§4.1). This is recorded in `docs/CODEX-GOREV-2.md`.

### 3.3 Modalities

| Modality | Source | Representation | Role |
|---------|------------------------------|--------------------------------------------------|--------------|
| Audio | Recorded at 48 kHz, resampled to 16 kHz mono for the models | XLS-R 300M [13] layer 12, mean-pooled over the unit ± 0.5 s, PCA 128. Plus 10 prosodic features (duration, RMS, silent-frame ratio, f0 mean and slope via pYIN, spectral flatness, neighbouring pauses). | How the unit is said |
| Text | Recut Türkçe transcript (mlx-whisper large-v3-turbo [15] with name hints, two passes, gap refill and hallucination removal) | Turkish BERT (`dbmdz/bert-base-turkish-cased`) [14] mean over the unit and ± 10 words, PCA 128. Plus 4 lexical flags (filler list, repeated word, n-gram repetition, untranscribed region). | What the unit is |

**The text block receives no duration, pause or timestamp columns.** `evaluation/check_leakage.py` checks the column names. It is not fully independent of time and audio: the n-gram repetition flag looks back over 30 seconds, the untranscribed flag comes from the audio-based segmentation, and all systems share the same ASR-derived units. Both modalities come from the same signal. The transcript adds knowledge learned from external text by the ASR and BERT models, not a new observation. We state this limitation openly (§7).

### 3.4 Training versus deployment inputs

Training uses separate microphone tracks per speaker and the editor's timelines. Deployment receives one mixed file. Two tests target this gap: MECRA 4 mixed to one channel, and POSER, which was recorded on one device (§6.4).

---

## 4. Architecture and learning

### 4.1 Task

For each unit (a transcribed word, or a voiced region of at least 150 ms without a word), predict cut or keep.

### 4.2 Systems

| System | Description |
|----------------------|------------------------------------------------------------------------------|
| `none` (implicit) | Cut nothing. Corrections = all editor cuts. |
| `rule_dur` | Cut *short, quiet* units: duration and energy upper limits, tuned on dev |
| `duration` (post-hoc) | Cut *long* units: duration of at least T, with T chosen on dev. Added after the test, because `rule_dur` collapsed |
| `rule_filler` | Cut filler-list words and untranscribed voiced regions, and the first copy of an adjacent repeat |
| `audio` | L2 logistic regression on the audio blocks (units still come from the shared ASR segmentation) |
| `text` | L2 logistic regression on the text blocks |
| **`early`** | L2 logistic regression on the concatenated blocks (**main system**) |
| `late` | Stacked logistic regression on the audio and text probabilities |
| Ablations | `early` without XLS-R; `early` without BERT; lexical flags only |
| `cutback`, `cutback+early` | Competitor, and the competitor combined with our model (secondary, valid only where Cutback's output survives) |

**What learns:** the feature scaling, the PCA projections and the logistic regression weights. The encoders (XLS-R, BERT, Whisper) are frozen.

**Model selection:** leave-one-episode-out over MECRA 1–3, with C and the decision threshold chosen inside training folds to minimise corrections per 10 minutes. The test model is trained on MECRA 1–3 with the median fold C and threshold, over 5 seeds.

**Deployed tool:** majority vote of the 5 seed models. Pauses longer than 300 ms are shortened to 140 ms. These values are the 90th percentile and the median of the kept inter-word pauses in the editor's MECRA 1–3 final edits [[configs/pause.json]]. This is a descriptive estimate, not learned. Rendering uses 10 ms crossfades from the source audio. The released version also applies the speech protection rule of §6.9. The results in §6.4–6.6 and §6.8 were recorded without it. In §6.7, the typical passage and the failure passage were recorded without it, and the listening and noise examples with it.

### 4.3 Second iteration (reported for transparency)

After the first development results, we tried one bounded text improvement (the candidate token's own embedding, plus a fold-internal smoothed word cut-rate). It improved text alone slightly, but worsened `early` on development data (98.2 → 111.9), so the pre-stated rule kept v1 [[results/version_comparison.csv]]. No other variants were tried.

### 4.4 Implementation

![Figure 1. The deployed tool. Only the PCA projections and the logistic regression weights are learned; the encoders are frozen, and the protection and pause rules are fixed.](figures/fig1_architecture.svg){width=100%}

The package `autocut/` holds the deployed tool, Auto-Cut. `asr/` contains the Recut Türkçe transcription engine, embedded in the package so the tool does not depend on a separate installation; its word output is byte-identical to the standalone engine on the example passage and on MECRA 4 (12,741 words) [[results/deploy/asr_equivalence.csv]]. `blocks.py` builds the feature blocks, `infer.py` loads the 5 frozen seed models, `__main__.py` runs the command line and the majority vote, `protect.py` applies the speech protection rule, `render.py` applies the pause rule and crossfade rendering, and `telemetry.py` records time and memory. The command is `python -m autocut edit input.wav --out out/`; it writes `edited.wav`, the list of cuts with times and scores (`cuts.csv`) and a run record (`run.json`). `python -m autocut app` opens a local web interface (§6.8). Earlier runs in `results/deploy/` were recorded under the former package name `podcast_cut_tr` and the former Turkish file names. The research pipeline (`scripts/`) and the independent evaluation (`evaluation/`) are kept separate from the tool.

---

## 5. Experimental protocol

- **Split by episode:** MECRA 1–3 for development, MECRA 4 held out. POSER was not used to fit or select the classifier, its thresholds, the pause rule or the protection rule. After the test, the two clean POSER recordings contributed to the threshold of the noise warning (§6.8), which never changes an edit.
- **Freeze:** model version, the `early`, `audio` and `text` systems, their C values, thresholds and seeds were written to `configs/frozen.json`, hashed (SHA-256 `f4d0a384…`), and committed (`dbd2af5`, tag `pre-test-freeze`) before the test labels were computed. The test predictions were made once; later analyses reuse them. The frozen practical plan combined `early` with Cutback; the standalone tool with a 5-model vote replaced it after the test. The `late`, ablation and rule systems were derived from development data only, and bound to the test-opening record (`results/test/opened.json`) rather than to the tagged freeze. The 5-model vote, the pause rule and the demo passages were chosen after the test and are post-hoc product choices; the pause rule uses MECRA 1–3 only. The duration rule, the equal-count and window-size analyses, the error analysis of §6.6 and everything in §6.4 and §6.7–6.9 are also post-hoc. An independent code review (`docs/CODEX-REVIEW.md` §3) found no path from MECRA 4 into PCA, C or thresholds. Hash checks verify the recorded files; they cannot prove that nobody looked at the test data earlier.
- **Scoring:** an independent scorer (`evaluation/`, standard library only, written separately from the pipeline, with 9 hand-computed unit tests). It reports corrections per 10 minutes, F1, balanced accuracy and AUC, and 95% CIs from a cluster bootstrap over 180 s windows (2,000 resamples), paired across systems: every resample uses the same windows for all systems, and window error counts are averaged over seeds before percentiles are taken. These intervals are conditional on the trained models and on one test episode; they do not cover variation across speakers, recordings or retraining. Exact McNemar tests are included. Leakage checks cover timing columns in text blocks, episode-level splits and frozen thresholds.
- **Error analysis:** `evaluation/error_breakdown.py` (independent, standard library only) groups the frozen test errors by unit kind, word class, duration, speaker, overlap and adjacent repetition, and compares `early` with `audio` where they disagree.
- **Robustness:** `text_missing` (fall back to audio), `text_small_asr` (Whisper small), `text_plain_whisper` (no Recut Türkçe additions), `text_shuffled` (100 permutations within episode and unit type), `audio_noise_10db` (white noise, audio features recomputed).
- **Randomness:** 5 seeds. Means are reported, and per-seed values are in the CSVs.

---

## 6. Results

### 6.1 Development (MECRA 1–3, leave-one-episode-out)

| System | Corrections / 10 min |
|---|---:|
| `early` | **98.2** |
| `early` − BERT | 101.2 |
| `audio` | 104.7 |
| `late` | 107.3 |
| `early` − XLS-R | 113.8 |
| `none` (keep everything) | 166.7 |
| `text`, `rule_dur`, `text_lex_only` | 166.7 (identical to `none`: no unit passes their thresholds) |
| `rule_filler` | 236.1 |

Source: [[results/eval/dev/dev123/scores_dev.csv]]. On MECRA 2, the only episode with a reliable Cutback output, Cutback leaves 96.4 corrections per 10 minutes. `cutback+early` leaves 77.1, and the paired CI is below zero for all 5 seeds. On MECRA 1 there is no gain (70.8 versus 71.5) [[results/eval/dev/impact.csv]].

The advantage of `early` over `audio` is not uniform across the development episodes. On MECRA 2 the two are level (95.8 versus 95.6, `results/eval/dev/comparison.csv`).

### 6.2 Held-out test (MECRA 4, run once)

| System | Corrections / 10 min [95% CI] |
|---|---:|
| **`early`** | **86.4 [71.5, 99.9]** |
| `audio` | 90.1 [76.9, 102.9] |
| `early` − BERT | 90.1 [76.7, 102.9] |
| `late` | 93.9 [80.3, 106.7] |
| `early` − XLS-R | 102.5 [87.4, 116.5] |
| `duration` ≥ 0.79 s (post-hoc) | 143.3 [125.1, 159.3] |
| `none` (keep everything) | 179.3 [158.5, 199.1] |
| `text`, `rule_dur`, `text_lex_only` | 179.3 (collapse to `none`; `text` makes 1.2 cuts per seed) |
| `rule_filler` | 237.4 |

Source: [[post-hoc/results/test.csv]] (means over 5 seeds), per-seed values in [[results/test/eval/all/scores_test.csv]] (seed 0: `early` 86.1, `audio` 88.8). Claude re-scored the frozen prediction files with `evaluation/score.py` and obtained the same values.

- **`early` versus `audio`:** −3.7 corrections per 10 minutes, paired 95% CI [−7.0, −0.6] [[post-hoc/results/paired.csv]]. Criterion 2 is met on this episode, but the effect is small.

![Figure 2. Held-out test. Dots are means over 5 seeds; lines are 95% window-bootstrap intervals.](figures/fig2_heldout.svg){width=92%}

- **A stronger simple reference (post-hoc).** The duration rule chosen before the test removed *short*, quiet units and collapsed to cutting nothing, so it was a weak baseline. The opposite rule, cutting every unit of at least T seconds, is much stronger, because the editor often tightens long units (§6.6). With T = 0.79 s chosen on MECRA 1–3 only, it leaves 143.3 corrections per 10 minutes on the test episode and 148.5 in leave-one-episode-out development. `early` is better by 56.9 (paired 95% CI [51.0, 62.5]) and `audio` by 53.2 [[post-hoc/results/duration_baseline.csv]]. The learned models therefore do much more than detect long units. Without units of 1 s or longer, the rule leaves 142.6, against 150.9 for `none` and 86.1 for `early`. We added this rule after seeing the test, but its threshold does not use test data.
- **Versus doing nothing:** `early` recovers ≈ 59% of the 1,711 editor cuts. 89.5% of its proposed cuts are correct (mean over seeds: 1,004.8 correct, 117.6 wrong, 706.2 missed) [[post-hoc/results/test.csv]].
- **What the ablation shows.** Without BERT, `early` falls back to the level of `audio` (90.1 for both). On this episode the lexical flags alone therefore add nothing, and the text gain appears only with the BERT block. On the development episodes the flags kept part of the gain (101.2 versus 104.7 for `audio`). Without XLS-R the loss is much larger (102.5).
- **Where the fusion gain comes from.** With their frozen thresholds, `audio` cuts more: it recovers more editor cuts (recall 62.3% versus 58.7%) but makes almost twice as many wrong cuts (214.2 versus 117.6) [[post-hoc/results/test.csv]]. To separate ranking from operating point, we compared post-hoc at an equal number of cuts: for each seed, `audio`'s K highest-scored units, where K is the number `early` cut. `audio` then leaves 89.8 corrections per 10 minutes against `early`'s 86.4, a difference of −3.4 (paired 95% CI [−6.1, −0.6]), and `early` is better in all 5 seeds [[post-hoc/results/review/equal_count.csv]]. The choice of metric matters here: with the frozen thresholds, `audio` has the slightly higher mean cut F1 (0.713 versus 0.709), because F1 also rewards its additional correct cuts, while our metric counts only the errors that remain [[results/test/eval/all/clean/scores_test.csv]]. Most of the gain survives at equal cut counts, although the mean AUC differs little (0.882 versus 0.878) [[results/test/eval/all/scores_test.csv]]. Almost all of the net gain is on the author's own track (35.0 of 35.4 net wins per seed where the two systems disagree) [[evaluation/results/test/fusion_gain.csv]], so it may not transfer to other speakers.
- **Window-size sensitivity (post-hoc).** The `early` − `audio` interval is [−6.8, −0.7] with 60 s windows and [−7.4, −0.1] with 300 s windows [[post-hoc/results/review/sensitivity.csv]]. The upper bound approaches zero with the coarsest windows.
- **Cutback on MECRA 4 is not a valid comparison.** The surviving "rough cut" sequence agrees with the final edit on 98% of units, so it was very likely already hand-edited. Cutback results on MECRA 3 and 4 are therefore not used.

### 6.3 Robustness (MECRA 4)

| Condition | `early` | Change |
|---|---:|---:|
| Clean | 86.4 | — |
| Text missing (fallback to audio) | 90.1 | +3.7 |
| Whisper small transcript | 86.1 | −0.3 |
| Plain Whisper (no Recut Türkçe) | 87.3 | +1.0 |
| Text shuffled (mean of 100) | 87.3 | +0.9 |
| 10 dB white noise | 157.3 | +71.0 |

Source: [[post-hoc/results/conditions.csv]].

**Reading.** Removing text costs 3.7, but shuffling it within units of the same kind costs only 0.9. Shuffling keeps whether a unit was transcribed, so it removes word identity but not transcription status. It moves the whole contribution of the text block, not single words. We therefore find no evidence that the gain depends on the identity of individual words; this does not prove that word meaning is irrelevant. Text-missing is a fallback on the same ASR-derived units, and noise changes the audio features while segmentation and text stay fixed, so neither is an end-to-end ASR failure test. Recut Türkçe's improvements over plain Whisper matter little for this task. They target names, not cut decisions. Noise is the dominant risk, because the model relies mainly on audio.

### 6.4 Deployment: single mixed channel, full tool

| Recording | Tool [95% CI] | Cut nothing | Difference [paired 95% CI] | Cut F1 | Output / editor length |
|------------------------------|----------------:|--------:|--------------------:|------:|---------:|
| MECRA 4 mixed (post-hoc) | 82.1 [68.1, 94.6] | 163.6 | −81.6 [−93.3, −70.4] | 0.69 | 1.19 |
| POSER 0 (unseen show, 1 recorder) | 55.5 [41.5, 74.4] | 62.2 | −6.6 [−27.8, 23.6] | 0.57 | 0.94 |
| POSER 2+1 bonus (unseen) | 52.0 [36.4, 73.8] | 60.2 | −8.2 [−17.4, 1.3] | 0.55 | 0.96 |

Corrections per 10 minutes. Source: [[results/deploy/summary.csv]], [[post-hoc/results/deployment_baseline.csv]]. The longer MECRA 4 output is expected, because the tool does not make the editor's long content cuts.

**The gain does not clearly transfer to the other show.** On MECRA 4 the tool halves the corrections. On both POSER recordings the difference from cutting nothing is small and its interval includes zero, so criterion 1 is met on MECRA 4 (here and in §6.2) but not shown on POSER. One reason is that the editor cuts much less there: 4.6% of the scored units in both recordings, against 16.3% on MECRA 4. The tool finds a similar share of these cuts (59% and 53%, against 57% on MECRA 4), but almost half of its own cuts are wrong (90 of 200 and 90 of 211), and the wrong cuts cancel most of the benefit. The post-hoc duration rule of §6.2 is worse than cutting nothing on POSER (82.0 and 106.8), so the learned model transfers better than that rule, but a new show or editor probably needs its own examples or threshold. We added this comparison after the test.

The pause distribution of the output approaches the editor's (MECRA 4 median and P90: raw 320 / 1,200 ms, editor 140 / 320 ms, tool 140 / 350 ms) [[results/deploy/pauses.csv]].

**Caveats.** The 5-model vote was added after the test, so MECRA 4 mixed is post-hoc. POSER labels are noisier (alignment correlation 0.80–0.84). A post-hoc stress test that shifts transcript times by ±40 ms moves the scores by 1–3 corrections per 10 minutes (MECRA 4 mixed 82.0–84.4, POSER 0 54.6–58.5, POSER 2+1 50.4–52.5) [[post-hoc/results/review/alignment.csv]]. Output length close to the editor's says nothing about intelligibility or edit quality.

### 6.5 Resources

Apple M5 Pro, 24 GB. Recut Türkçe transcription has a real-time factor (RTF) of 0.038 per speaker track (pooled over the 8 MECRA tracks). XLS-R features have RTF 0.021 and peak process RSS 1.1 GB. BERT has RTF 0.006. The end-to-end tool runs at RTF 0.09–0.16 with a peak process memory of 1.0–3.3 GiB [[results/deploy/summary.csv]] [[results/resources.csv]], [[post-hoc/results/resources.csv]], [[results/deploy/*/calisma.json]], [[results/deploy/first_run.json]]. All processing is local and needs no paid service. On a fresh environment, installing the dependencies took 38 s and the first edit of the 60 s example, including the one-time 3.3 GB model download, took 79 s; the installed environment needs about 6 GB of disk. Criterion 3 is met.

### 6.6 Failure analysis

This section is post-hoc. The table is for `early` on MECRA 4, averaged over the 5 seeds, from `evaluation/error_breakdown.py`, which Claude wrote independently of the pipeline [[evaluation/results/test/error_breakdown.csv]]. The notes below the table say where they use one seed, development data or another analysis.

| Group | Units | Editor cut rate | Recall | Precision | Error rate |
|----------------------------------------------|---------:|--------------:|---------:|----------:|-----------:|
| All | 9,916 | 17.3% | 58.7% | 89.5% | 8.3% |
| Filler words (`eee`, `şey`, `hani`, `yani`, …) | 490 | 26.1% | 69.4% | 91.4% | 9.7% |
| Function words (`bir`, `bu`, `ve`, `da`, …) | 1,896 | 22.2% | 68.1% | 90.1% | 8.7% |
| Content words | 7,152 | 14.2% | 54.1% | 90.5% | 7.3% |
| Untranscribed voiced regions | 378 | 38.4% | 54.8% | 79.7% | 22.7% |
| Units shorter than 0.2 s | 2,582 | 7.8% | 13.4% | 62.8% | 7.4% |
| Units 0.2–0.5 s | 5,413 | 10.6% | 34.4% | 75.4% | 8.2% |
| Units 0.5–1 s | 1,643 | 40.3% | 77.2% | 93.2% | 11.4% |
| Units 1 s or longer | 278 | 97.5% | 99.1% | 100% | 0.9% |
| Overlapping the other speaker | 849 | 27.6% | 56.8% | 84.4% | 14.8% |
| Single speaker | 9,067 | 16.3% | 59.0% | 90.4% | 7.7% |

![Figure 3. (a) Share of the editor's cuts found on MECRA 4, by unit duration. (b) Corrections for `early` when its input is missing, degraded or shuffled.](figures/fig3_behaviour.svg){width=100%}

- **Short units are the main failure.** Most missed cuts are short words: below 0.5 s the model finds only 13–34% of the editor's cuts.
- **Long units are a label artefact, not an easy success.** Of the 271 positive units of 1 s or longer, only 27 were fully removed; 244 passed the 50% rule with some audio kept, and most of them are largely silent inside the ASR word interval (median 62% quiet frames versus 35% for shorter positive words) [[post-hoc/results/review/long_spans.csv]], [[post-hoc/results/review/word_energy.csv]]. This is consistent with the editor tightening pauses inside long ASR word intervals rather than removing words, although an energy measure cannot confirm which sounds were kept. Excluding all units of 1 s or longer, whether or not they are tightened pauses, lowers `none` from 179.3 to 150.9 but leaves `early` (86.1) and `audio` (89.8) almost unchanged [[post-hoc/results/review/short_units.csv]]. The headline gain over `none` is therefore partly inflated by these units; against `none` without them it is 64.8 rather than 93.0 corrections per 10 minutes. Corrections per 10 minutes count unit decisions, not editing time saved.
- **Tempo cuts of ordinary words.** The most frequently missed tokens are untranscribed voiced regions (63) and `bir` (33), `bu` (16), then `şey`, `ya`, `yani`, `ben`, `aslında`, `çünkü`, `hani` (seed 0) [[evaluation/results/test/top_words.csv]]. Several of these are fillers in context, but `bir`, `bu` and `ben` are mostly tempo or false-start cuts that local evidence cannot separate from fluent use.
- **Untranscribed voiced regions are the least reliable unit.** Their error rate is 22.7%, and one in five of their predicted cuts is wrong. These regions mix breaths, laughter, fillers and microphone bleed.
- **Overlapping speech.** The error rate doubles where both speakers talk (14.8% versus 7.7%); the development set shows the same pattern (15.6% versus 7.5%) [[results/error_analysis/overlap.csv]]. In the single-channel tool, a backchannel (`Aynen`, `Evet`) over the other speaker cannot be removed separately, and cutting it removes the speech under it. See the failure demo (§6.7).
- **Confident wrong cuts.** The highest-scoring wrong cuts are a short standalone backchannel (`Aynen.`), a number at the start of a sentence, a sentence-initial `Ve`, and an untranscribed region between two sentences [[evaluation/results/test/listen_list.csv]].
- **Noise** removes almost all of the model's cuts: at 10 dB SNR `early` makes 4.4 wrong cuts and misses 1,496.6 editor cuts [[post-hoc/results/conditions.csv]]. Under this noise the model makes almost no cuts, so the tool would return audio close to the raw input apart from the pause rule. This was measured on the unit decisions only; we did not measure an end-to-end ASR failure on the full episode. §6.7 shows one end-to-end example.

### 6.7 Demonstrations

All demos were **selected after looking at the outcomes**. The typical passage (MECRA 4, source 78:56–79:56) was chosen because its error rate is close to the episode's (12 errors in 147 units). It is public in `examples/` as raw audio, the editor's edit and the tool's output, recorded before the protection rule of §6.9. Figure 4 shows where the tool and the editor cut in this passage. Both remove most of the hesitations between 26 and 36 s, while only the editor removes the stretch around 44 s. The words around 10 s belong to a long content cut by the editor (light blue), which is excluded from scoring. The failure passage (source 56:14–57:14, error at 56:44.4) shows a wrong cut during simultaneous speech: on one channel, cutting a backchannel also removes 250 ms of the other speaker. This error also occurs with the protection rule. The audio is private and available only for the presentation. [[results/deploy/demo.csv]]

**Listening example.** `examples/listening_raw.wav` and `examples/listening_tool.wav` hold a short passage from the same episode, taken from the full-episode run with the protection rule on. The tool removes a long "eee" and shortens four pauses, and 14.6 seconds become 11.0. In this passage the tool makes no wrong cut and misses none of the editor's 4 cuts among 32 scored units. It was chosen because it sounds clean, so it shows what a good result sounds like and says nothing about the average; the typical passage above does that. The same clip is played in the presentation. `post-hoc/listening_example.py` rebuilds the output from the raw excerpt and the saved cut list. [[post-hoc/results/listening_example.csv]]

**Public degraded input.** `examples/add_noise.py` adds white noise at 10 dB SNR to the typical passage with a fixed seed, so anyone can repeat this failure with the released tool, including its transcription step. The protection rule is on in both runs.

| Input (60 s) | Words found | Units the model selects | Model cuts | Pause cuts | Output | Warning |
|:-------------------|-----:|--------:|-----:|-----:|------:|:------|
| Clean | 160 | 13 | 13 | 13 | 47.5 s | no |
| White noise, 10 dB | 140 | 7 | 2 | 0 | 58.8 s | yes |

Source: [[examples/noisy_result.csv]].

With noise the tool returns the passage almost unedited and shows the noise warning. The transcript also changes: 20 of the 160 words disappear and 13 are replaced. This agrees with §6.3, where the same noise level makes `early` miss 87% of the editor's cuts [[post-hoc/results/conditions.csv]]. It shows the role of each modality as well: noise degrades the audio features directly and the text through the transcription. One passage and one noise level are an illustration, not a robustness measurement.

![Figure 4. The public example, before the protection rule of §6.9. Top: raw waveform. Below: spans removed by the model, spans shortened by the pause rule, and units the editor cut (light blue: inside a content cut of 10 s or longer, not scored). Ambiguous units are not marked.](figures/fig4_example.svg){width=100%}

### 6.8 Application and product settings (post-test)

Auto-Cut runs as a local web page (`python -m autocut app`, or the `Auto-Cut.command` launcher on macOS). The user drops one or more WAV files, chooses a cut density and presses *Edit*; the page shows progress and returns the edited audio, the cut list and a raw-to-edited duration summary (Figure 5). Nothing leaves the computer except the one-time model download. The three settings below were added after the test and do not change the frozen models; all numbers are post-hoc product measurements.

**Cut density** changes only the number of model votes needed to cut a unit: 4 of 5 (*Conservative*), 3 of 5 (*Normal*, the default and the setting of §6.4) or 2 of 5 (*Aggressive*) [[results/deploy/density.csv]].

| Recording | Conservative | Normal | Aggressive |
|---|---:|---:|---:|
| MECRA 4 mixed | 81.8 | 82.1 | 81.9 |
| POSER 0 | 52.2 | 55.5 | 60.5 |
| POSER 2+1 bonus | 48.5 | 52.0 | 55.1 |

*Corrections per 10 minutes.* On POSER the conservative setting needs fewer corrections; on MECRA 4 the setting hardly matters. Cutting nothing leaves 62.2 and 60.2 on POSER (§6.4). We kept *Normal* as the default, because choosing the default on these recordings would use them for tuning.

**Several microphones.** When one file per speaker is given, each track is transcribed and voted on separately, as in training, and a time span is removed only where every track is either cut or silent. On MECRA 4 this was *worse* than the single mixed channel: 95.9 versus 82.1 corrections per 10 minutes, cut F1 0.65 versus 0.69, output 1.23 versus 1.19 times the editor's length [[results/deploy/multitrack.csv]]. It made more wrong cuts (198 versus 113) and missed more of the editor's cuts (717 versus 670). The rule never removed speech that one track kept, and its output was longer. We did not isolate the cause; microphone bleed, which keeps the other track from being silent, may explain part of the missed cuts. The single mixed channel stays the recommended input.

**Noise warning.** The tool estimates the level difference between speech frames and the quietest 10% of frames. Below 18.2 dB it still edits the file but warns that fewer cuts may be made. The threshold separates the clean MECRA tracks (42.9–49.6 dB) and the clean POSER recordings (19.3–19.5 dB) from the 10 dB noise condition (15.7–17.1 dB) [[results/deploy/noise_estimate.csv]]. It was set using these same recordings and lies close to the clean single-recorder values, so a clean recording made with one device may still trigger the warning.

![Figure 5. The Auto-Cut interface.](../app.png){width=85%}

---

### 6.9 Independent recordings and speech protection (post-hoc)

**Independent recordings.** We ran the tool on five openly licensed Turkish shows by other speakers from the Internet Archive. We found no public Turkish recording with both a raw and an edited version, so these shows have no editor labels and this is not an accuracy test. Each excerpt is the ten minutes that start at one third of the file, a rule fixed before any run. We transcribed each output again and checked whether the kept words next to a model cut were still recognised. The control has the same pause rule but no model cuts. The first run used the tool without protection, and its two problems led to the rule below. The arrows show the second run, with the rule.

| Recording (licence) | Model cuts | Output (min) | Words lost next to a cut | Same words in the control |
|:-----------------------------|----:|---------:|-----------:|--------:|
| Gerisi Hikaye 4, three hosts (CC0) | 111 | 8.2 → 8.7 | 8.6% → 4.3% | 1.1% |
| Gözlem Odası, radio talk (CC0) | 69 | 7.8 → 8.5 | 17.5% → 15.0% | 7.5% |
| Tuhaf Geçmiş, two hosts (CC BY 4.0) | 133 | 7.2 → 7.6 | 14.3% → 9.1% | 4.6% |
| Müşterek Yerimiz 38, two hosts (CC BY 4.0) | 87 | 8.3 → 8.5 | 15.6% → 13.9% | 5.7% |
| Bahane, talk in a room (CC BY-SA 3.0) | 34 | 6.4 → 9.6 | 58.6% → 46.6% | 0.0% |

Source: [[post-hoc/results/external_summary.csv]], [[post-hoc/results/external_summary_protected.csv]].

**Two problems in the first run.** In the noisy Bahane recording, which triggered the noise warning, the transcript is unreliable and the tool removed long voiced regions without a transcript, up to 38 s each. No such region in training was longer than 1.04 s. In the other shows, words next to a cut were lost more often than in the control.

**Speech inside correct cuts.** The unit score cannot show this damage, because a unit counts as cut when at least half of it is gone (§3.2). We therefore compared the tool with the editor's timeline in 10 ms frames. On MECRA 4 the tool removes 47.4 s of voiced audio per 10 minutes that the editor kept. Many of these frames lie in long words that the editor only tightened.

**Protection rule.** Voiced regions longer than 1.04 s are never cut, and when at least half of a cut word is quiet, its voiced parts are kept. Voiced parts shorter than 50 ms can still be removed. The one-half threshold gave the lowest speech error on MECRA 1–3 among the values we tried (43.8 to 38.2 s per 10 minutes). Out-of-fold votes exist for 17,271 of the 21,802 development units; the others were treated as kept. The classifier is unchanged. The rule is on by default in the application, and `--no-protect` turns it off.

| Recording | Kept speech removed (s / 10 min) | Speech error (s / 10 min) | Change in speech error [95% CI] | Corrections / 10 min |
|:----------------|----------:|----------:|---------------:|---------:|
| MECRA 4 mixed | 47.4 → 24.0 | 82.0 → 66.4 | −15.6 [−18.0, −13.1] | 82.1 → 89.4 |
| POSER 0 | 37.0 → 28.0 | 51.8 → 44.5 | −7.4 [−12.3, −4.0] | 55.5 → 55.9 |
| POSER 2+1 bonus | 39.9 → 29.3 | 54.3 → 45.2 | −9.1 [−14.9, −5.4] | 52.0 → 49.9 |

Source: [[post-hoc/results/speech_protection.csv]]. Speech error adds voiced audio wrongly removed and wrongly kept. Its rates use 10 minutes outside long content cuts, while corrections use 10 minutes of raw audio. On the mix, a frame counts as kept by the editor if either track keeps it.

**Reading.** The rule reduces the speech error on all three recordings with editor timelines, and fewer words next to a cut are lost on all five independent shows. The loss still stays above the control, so cuts still damage some words. Away from cuts, the loss rose on Gözlem Odası (3.4% to 6.4%, control 5.1%) and fell on the other four. The rule leaves more material for the editor to remove, and unit corrections on MECRA 4 get worse. We prefer it for a tool without a review step, because a listener cannot recover a deleted word. The rule was designed after these recordings had been inspected, so this is not a held-out result. Voiced frames come from an energy threshold and can include noise.

---

## 7. Limitations and conclusions

- **One editor, two shows, six episodes, one held-out MECRA episode.** CIs are cluster bootstraps within episodes and do not cover between-episode variance.
- **Labels are the editor's final timeline.** They mix disfluency removal with tempo choices, and units with less than half of their duration removed are excluded as ambiguous, while units with at least half removed count as cut.
- **The benefit is shown on one show only.** On the two POSER recordings the tool is not clearly better than cutting nothing (§6.4). Halving the corrections is a result for MECRA 4, not a general property of the tool. With the protection rule on, the full tool leaves 89.4 corrections per 10 minutes there, not 82.1 (§6.9).
- **The competitor comparison rests on one episode** (MECRA 2). Original Cutback output was not preserved for the others.
- **Both modalities derive from one microphone signal.** The measured text benefit is small and was measured on one test episode. Most of it remains at an equal number of cuts, and most of it survives shuffling, so we could not show that it depends on the words of each unit.
- **The fusion gain is concentrated on one speaker** (the author's own track), so it may not transfer to other speakers.
- **Simple baselines are weak.** The two rules fixed before the test failed: one collapsed to keeping everything and the other is worse than that. The stronger duration rule (§6.2) was added after the test. Beating it does not mean beating every reasonable rule.
- **Positive labels include tightened pauses** inside long ASR word intervals (§6.6), so a cut label is a timeline fact, not a certified removed word.
- **The main score hides partial cuts.** It counts units, so speech removed inside a correctly cut unit is not an error (§6.9).
- **No listening test with independent listeners** was run.
- **The product settings of §6.8 were evaluated on the same recordings** used for the deployment test, after the test; they show the direction of each setting, not a tuned improvement.

**Conclusion.** Learning from an editor's existing project files is a practical source of supervision. A small fused model over frozen encoders reduces corrections on an unseen episode from 179.3 to 86.4 per 10 minutes (52%), or from 150.9 to 86.1 (43%) once units of 1 s or longer are excluded, and the tool runs locally at under a fifth of real time on full recordings. On a second show, where the editor cuts far less, we could not show a benefit over leaving the recording as it is. On the held-out episode, fusion with the transcript helps slightly over audio alone, also at an equal number of cuts. The gain is not uniform: on development episode MECRA 2 the two are level (§6.1). We find no evidence that it works through the identity of individual words. We report this as the main multimodal finding rather than overstate it. The unit score also hid deleted speech, which only the independent recordings and a comparison in time revealed. A next version should learn from cut boundaries, not only from whole words, and adapt to how much a show is cut.

---

## 8. Reproducibility

- **Environment:** Python 3.12 on Apple silicon, packages pinned in `requirements-de.txt` (plus an inference-only NumPy 2.3.5 layer, see `README.md`). Encoder revisions are pinned in `docs/DEV-DE.md` and `README.md`; Recut Türkçe, XLS-R, BERTurk and Whisper are external dependencies (`THIRD_PARTY.md`).
- **Public, audio-free scoring:** the repository contains unit tables without transcript text, the 5 frozen models, the saved prediction files and the score files. The predictions themselves cannot be regenerated without the private audio features. `python3 -B evaluation/test_scoring.py` runs the scorer's 9 tests; `python3 -B scripts/reproduce.py test` (and `dev`, `mecra4`, `poser0`, `poser2bonus`) re-computes the score tables from the saved predictions; `python3 -B post-hoc/review_diagnostics.py` re-computes the review analyses that do not need transcripts. A fresh clone reproduced all 83 result rows exactly with Python 3.12.
- **Private reconstruction:** the full pipeline from Premiere projects to the test run (`README.md`, "Private research workflow") needs the raw recordings, projects and transcripts, which are not public. The word-class rows of §6.6 need the transcript text, and two of its source files (`evaluation/results/test/top_words.csv` and `listen_list.csv`) are withheld because they contain transcript words.
- **Tables and figures:** the section "Report tables and figures" of `README.md` lists the saved file, the command and the required inputs for every table and figure. With the standard library, `post-hoc/robustness_table.py` re-computes §6.3, `post-hoc/duration_baseline.py` the duration rule and `post-hoc/deployment_baseline.py` the comparison with cutting nothing in §6.4. `docs/report/make_figures.py` redraws Figures 1–4 from public files (needs Matplotlib and NumPy).
- **Independent recordings:** `post-hoc/external_check.py` downloads the five shows, checks their SHA-1 values and repeats §6.9 on a Mac, with or without the protection rule. `post-hoc/speech_protection.py` needs the private timelines.
- **Seeds:** 0–4 for every learned system; per-seed results are in the CSV files.
- **Runnable example:** `sh scripts/setup_app.sh`, then `.venv/bin/python -m autocut edit examples/tipik_ham.wav --out out/` (Apple silicon, Python 3.12; the first run downloads the transcription model). `python3 -B examples/add_noise.py reproduction/noisy.wav` makes the degraded input of §6.7, and `python3 -B post-hoc/listening_example.py` rebuilds the listening example (needs NumPy and SoundFile).

## 9. AI use

Disclosed as required: OpenAI Codex wrote and ran the pipeline code under the author's instructions. Claude (Anthropic) wrote the independent evaluation code (`evaluation/`), reviewed the design and results, and drafted this report. Codex also reviewed an early draft of this report (`docs/CODEX-REVIEW.md`) and the submitted version 1.2; version 1.3 corrects the errors it found. Claude checked version 1.3 again, and version 1.4 corrects two statements. The project idea, the data, the product decisions and the final text are the author's. Dates and tasks are listed in `AI_USAGE.md`.

## References

Web pages accessed 17–23 December 2026. Claude checked entries 1–15 against their sources on 21 December 2026 and entries 1, 8, 11 and 12 again on 22 December. Codex checked entries 1–15 on 22 December. Entries 6, 16 and 17 were read on 22 December. Claude read the pages of entry 3 again on 23 December.

1. Cutback Help Center, Clean up your video with Trim, help.cutback.video/en/articles/11659231-clean-up-your-video-with-trim
2. Cleanvoice API docs, docs.cleanvoice.ai/docs/v2/rest/configuration and /languages
3. Audo, audo.ai/remove-retakes and audo.ai/remove-filler-words
4. Descript, descript.com/ai/edit-for-clarity
5. Pixel+, pixelplusapp.com/tr/auto-cut
6. DiloCut, github.com/kvrios/dilocut-semantic
7. K. Benharrak, P. Peng, A. Pavel. TalkLess. UIST 2025. arXiv:2507.15202
8. R. Zhao et al. RoughCut-Bench: A benchmark for automatic video rough-cut with large vision-language models. arXiv:2611.24098, 2026 (its speech setting uses ASR transcripts only)
9. G. Zhu, J.-P. Caceres, J. Salamon. Filler word detection and classification: a dataset and benchmark. Interspeech 2022 (AVC-FillerNet)
10. A. Romana, K. Koishida, E. Mower Provost. Automatic disfluency detection from untranscribed speech. IEEE/ACM TASLP, 2024. arXiv:2311.00867
11. P. Khanna et al. StuD: A multimodal approach for stuttering detection with RAG and fusion strategies. IJCNLP-AACL 2025 (2025.ijcnlp-long.39)
12. M. H. L. Ferreira et al. Multimodal disfluency detection via acoustic-text fusion: comparing intended and verbatim ASR transcripts. DiSS 2025. isca-archive.org/diss_2025/ferreira25_diss.pdf
13. A. Babu et al. XLS-R: Self-supervised cross-lingual speech representation learning at scale. Interspeech 2022. arXiv:2111.09296
14. S. Schweter. BERTurk: BERT models for Turkish. Zenodo, 2020. doi:10.5281/zenodo.3770924
15. A. Radford et al. Robust speech recognition via large-scale weak supervision (Whisper). ICML 2023. arXiv:2212.04356
16. Dollop, Style learning, dollop.fyi/features/style-learning
17. Podcast-Cleanup-LLM, github.com/BeppeInfo/Podcast-Cleanup-LLM

## Appendix: where each requirement is addressed

| Assignment requirement | Section |
|---|---|
| Users, available information, success criteria | §1 |
| Closest alternatives, comparison table, four-part novelty statement | §2 |
| Data, access and ethics | §3.1 |
| Role of each modality, alignment, training versus deployment inputs | §3.2–3.4 |
| Architecture, which parts learn, main decisions | §4, Figure 1 |
| Simple reference system | §4.2, §6.2 (`rule_dur`, `rule_filler`, `duration`), §6.4 (cutting nothing) |
| Unimodal alternatives and ablations | §6.1–6.2, Figure 2 |
| Missing, corrupted or conflicting inputs | §6.3, Figure 3b |
| Quality and resource measurements | §6.2, §6.4, §6.5 |
| Failure analysis | §6.6, Figure 3a |
| Typical and failure demonstrations | §6.7, Figure 4, `examples/` |
| Independent recordings | §6.9 |
| Limitations | §7 |
| Reproduction, dependencies, seeds, example, table and figure scripts | §8, `README.md` |
| AI use | §9 |
