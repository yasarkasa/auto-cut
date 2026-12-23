# Automatic editing from a single mixed channel

**The main system is `early` on its own.** The five frozen v1 models score the words and voiced gaps taken from the Recut Türkçe transcript. Each model decides with its own threshold. In the tool, at least three cut votes make a cut. Nothing was retrained and no threshold was selected here. These runs were made before the speech protection rule of report §6.9. This page is a translation of the Turkish page that `scripts/deploy_report.py` writes, so running that script would replace it.

## First MECRA 4 test: two separate microphones

| Role | System | Corrections / 10 min | 95% CI |
|---|---|---:|---:|
| Main | early | 86.35 | 71.53–99.94 |
| Competitor | cutback | 18.03 | 9.17–27.67 |
| Secondary | cutback+early | 21.24 | 14.50–29.06 |

Learned systems are means over five seeds. The Cutback starting point is the oldest autosave, so its reliability is low: it may already have been edited by hand. Cutback is reported only as a competitor and is not used by the tool. [Detailed first report, in Turkish](../../post-hoc/README.md)

## Deployment condition: one channel

This is a new use condition on MECRA 4, an episode that had already been opened. Units were extracted again from the mix and a vote was used, so the difference from the first test should not be computed directly. The POSER recordings come from one device. The tool mixes stereo input to one channel with equal weights.

| Recording | Units | Ambiguous | Content | Scored | Cut | Wrong cuts | Missed | Corrections / 10 min | 95% CI | Cut F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MECRA 4 | 13309 | 817 | 2905 | 9587 | 1561 | 113 | 670 | 82.07 | 68.12–94.62 | 0.695 |
| POSER 0 | 4406 | 224 | 91 | 4091 | 188 | 90 | 78 | 55.55 | 41.52–74.39 | 0.567 |
| POSER 2+1 bonus | 5312 | 261 | 147 | 4904 | 228 | 90 | 107 | 51.97 | 36.41–73.85 | 0.551 |

Cutting nothing leaves 163.63, 62.16 and 60.15 corrections per 10 minutes on these recordings. On both POSER recordings the paired interval of the difference from the tool includes zero. See [deployment_baseline.csv](../../post-hoc/results/deployment_baseline.csv).

Each unit is labelled from the source interval of the dominant microphone. On MECRA 4, the dominant microphone is the original one with the higher mean frame energy in the same interval. Microphone gain, bleed and simultaneous speech can affect this estimate. POSER has a single source.

Units with at least half of their duration removed count as cut, and units kept in full count as kept. Partly removed units below one half, and units entirely inside a content cut of at least 10 seconds, are not scored. The denominator is the raw duration. Scores come from the independent `evaluation/score.py` command. Each recording uses 2,000 bootstrap resamples of 180-second windows, so the intervals show variation within a recording. The score given to the scorer is the share of model votes. Seed 0 in the scorer identifies the single combined decision file.

Corrections evaluate unit decisions. Pauses and total output length are measured separately below.

## Duration and resources

| Recording | Raw | Editor | Tool | Tool / editor | Run time (s) | RTF | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| MECRA 4 | 01:35:24 | 00:51:58 | 01:01:46 | 1.189 | 487.56 | 0.0852 | 3328.2 |
| POSER 0 | 00:30:15 | 00:25:57 | 00:24:29 | 0.944 | 283.52 | 0.1562 | 2248.9 |
| POSER 2+1 bonus | 00:37:54 | 00:32:57 | 00:31:39 | 0.961 | 260.66 | 0.1146 | 1058.9 |

The editor's duration is the whole verified Premiere sequence. The tool does not make long content decisions or add broadcast music, and the ratio reflects that too. A Recut step that had already been started was reused after a hash check, and its time is included. The measurements include the effect of jobs running at the same time. Peak RSS is the largest value of any single process. The macOS process memory footprint is a different measure, given separately in `calisma.json`. Because of GPU work it can be higher than RSS.

## Pause estimate

For the final edits of MECRA 1–3, the kept word segments were moved to the edited timeline and overlaps between the two tracks were merged. All positive gaps except the head and tail were pooled. The 2,235 gaps have a median of 140 ms and a 90th percentile of 300 ms. Internal pauses above the upper limit are shortened to the target. Protected voiced regions are not split. This is a descriptive estimate.

| Recording | Version | Count | Median (ms) | P90 (ms) | P95 (ms) | Total (s) |
|---|---|---:|---:|---:|---:|---:|
| MECRA 1–3 | Editor | 2235 | 140 | 300 | 390 | 386.09 |
| MECRA 4 | Raw | 1840 | 320 | 1200 | 1640 | 985.93 |
| MECRA 4 | Editor | 1184 | 140 | 320 | 460 | 215.61 |
| MECRA 4 | Tool | 1726 | 140 | 350 | 538 | 349.15 |
| POSER 0 | Raw | 540 | 200 | 842 | 1172 | 225.97 |
| POSER 0 | Editor | 539 | 180 | 460 | 522 | 121.89 |
| POSER 0 | Tool | 514 | 160 | 480 | 567 | 121.69 |
| POSER 2+1 bonus | Raw | 754 | 260 | 1000 | 1400 | 314.47 |
| POSER 2+1 bonus | Editor | 720 | 200 | 600 | 860 | 205.67 |
| POSER 2+1 bonus | Tool | 717 | 200 | 584 | 840 | 202.85 |

The comparison moves the word intervals of the same raw transcript to the actual timeline of each version. The gaps can contain sounds without words. Because voiced regions are protected, a measured gap between words can exceed the limit in the rule.

## Check of the final POSER sequences

| Episode | Sequence | Project (s) | Published (s) | Lag (s) | RMS correlation | Median per minute |
|---|---|---:|---:|---:|---:|---:|
| POSER 0 | ZOOM0665 - RoughCut | 1556.917 | 1556.976 | 0.04 | 0.8446 | 0.8827 |
| POSER 2+1 bonus | ZOOM0667 - RoughCut | 1977.125 | 1977.192 | 0.04 | 0.8015 | 0.8276 |

The audio envelope built from the ZOOM clips of each sequence was compared with the decoded samples of the published MP3. The sequence with the highest correlation among those within 1% of the published duration was used. RoughCut is the name of the sequence in the project. [All candidate sequences](sequence_audit.csv)

## Listening page

[demo/index.html](demo/index.html) describes two passages of 60 seconds of raw audio each. The editor's version was cut from the published audio and the tool's version from the full output WAV. The error rate per unit of the typical passage is close to the episode's. The second passage shows a cut by the tool during simultaneous speech that the editor kept. Its audio is private.

## Outputs

The full output WAVs are private and are not in the repository.

| Recording | Cuts | Run record | Scores |
|---|---|---|---|
| MECRA 4 | [CSV](mecra4/kesimler.csv) | [JSON](mecra4/calisma.json) | [CSV](eval/mecra4/scores_test.csv) |
| POSER 0 | [CSV](poser0/kesimler.csv) | [JSON](poser0/calisma.json) | [CSV](eval/poser0/scores_test.csv) |
| POSER 2+1 bonus | [CSV](poser2bonus/kesimler.csv) | [JSON](poser2bonus/calisma.json) | [CSV](eval/poser2bonus/scores_test.csv) |

[Usage, in Turkish](../../docs/URUN.md) · [Measurements](summary.csv) · [Pauses](pauses.csv) · [Checks](validation.json)
