# MECRA 4: two-microphone test and listening notes

**Main result: `early` on its own.** 86.35 corrections per 10 minutes over all units, from two separate microphones and averaged over five seeds.

Cutback is only a competitor. `cutback+early` is a secondary comparison. The tool works directly on single-channel audio: see the [single-channel results and newer demos](../results/deploy/README.md).

Git tag `pre-test-freeze`: `dbd2af59f01cb1e67b6176879f28f6949dce1fa5`

This text is a translation of the page that `report.py` wrote in Turkish. The numbers are unchanged. Four files were added later: `duration_baseline.py`, `deployment_baseline.py`, `robustness_table.py` and `listening_example.py`. The table "Report tables and figures" in the [main README](../README.md#report-tables-and-figures) lists every script.

The v1 package that was frozen before the test contained `early`, `audio` and `text`. The settings of the other systems were completed on MECRA 1–3 before the test labels were opened. `late` uses out-of-episode predictions. The C values and thresholds of the ablations are medians over the development folds. The hashes of the freeze and of the test scripts are recorded in `results/test/opened.json`.

Of 13,940 units, 785 ambiguous units and 3,239 units inside long cuts are not scored. This leaves 9,916 units in the full set and 8,343 in the set that Cutback left in place. Both sets use the same raw episode duration as the denominator.

**The Cutback starting point has low reliability.** The oldest automatic save was used. It may have been edited by hand earlier, which would make its number of errors look too low. The choice of the remaining units also depends on this save.

## Corrections per 10 minutes

Each learned system shows the mean of five seeds, and each fixed rule shows its single result. Brackets hold 95% intervals from shared source windows: 180-second windows, resampled 2,000 times. They measure variation inside this episode.

| System | All | Remaining |
|---|---:|---:|
| early | 86.35 [71.53–99.94] | 19.45 [13.73–26.08] |
| audio | 90.06 [76.85–102.85] | 28.85 [22.64–35.79] |
| text | 179.35 [158.55–199.08] | 16.31 [8.50–24.60] |
| late | 93.94 [80.33–106.69] | 37.76 [30.61–45.67] |
| early_no_ssl | 102.49 [87.40–116.52] | 34.05 [27.13–42.12] |
| early_no_bert | 90.15 [76.71–102.87] | 32.24 [25.74–39.43] |
| text_lex_only | 179.35 [158.54–199.05] | 16.25 [8.44–24.58] |
| cutback | 18.03 [9.17–27.67] | 16.25 [8.44–24.58] |
| rule_dur | 179.35 [158.54–199.05] | 16.25 [8.44–24.58] |
| rule_filler | 237.42 [211.35–261.95] | 103.14 [85.22–121.77] |
| cutback+early | 21.24 [14.50–29.06] | 19.45 [13.73–26.08] |

## F: conditions, all / remaining

Without text, `early` and `late` use the decision of the audio model directly. Systems that need text get no score. The shuffled condition permutes the text 100 times within the same episode and unit type. The command-line scorer contains the first permutation. The means here cover all 100 stored permutations. The scorer confirmed the error counts and intervals of the first permutation of each system and of every seed of the other conditions.

| System | clean | text_missing | text_small_asr | text_plain_whisper | audio_noise_10db | text_shuffled |
|---|---:|---:|---:|---:|---:|---:|
| early | 86.35 / 19.45 | 90.06 / 28.85 | 86.10 / 18.93 | 87.34 / 20.27 | 157.34 / 15.81 | 87.29 / 19.14 |
| audio | 90.06 / 28.85 | 90.06 / 28.85 | 90.06 / 28.85 | 90.06 / 28.85 | 164.65 / 15.85 | 90.06 / 28.85 |
| text | 179.35 / 16.31 | — | 179.96 / 16.88 | 179.35 / 16.25 | 179.35 / 16.31 | 179.42 / 16.34 |
| late | 93.94 / 37.76 | 90.06 / 28.85 | 93.79 / 37.59 | 93.79 / 37.57 | 162.03 / 15.77 | 94.02 / 37.89 |
| early_no_ssl | 102.49 / 34.05 | — | 109.87 / 38.03 | 105.37 / 34.95 | 171.68 / 16.65 | 108.18 / 36.49 |
| early_no_bert | 90.15 / 32.24 | 90.06 / 28.85 | 91.28 / 31.95 | 90.15 / 31.26 | 162.87 / 15.79 | 91.58 / 33.30 |
| text_lex_only | 179.35 / 16.25 | — | 179.35 / 16.25 | 179.35 / 16.25 | 179.35 / 16.25 | 179.35 / 16.25 |
| cutback | 18.03 / 16.25 | 18.03 / 16.25 | 18.03 / 16.25 | 18.03 / 16.25 | 18.03 / 16.25 | 18.03 / 16.25 |
| rule_dur | 179.35 / 16.25 | 179.35 / 16.25 | 179.35 / 16.25 | 179.35 / 16.25 | 179.35 / 16.25 | 179.35 / 16.25 |
| rule_filler | 237.42 / 103.14 | — | 228.51 / 87.84 | 226.94 / 87.21 | 237.42 / 103.14 | 245.65 / 107.93 |
| cutback+early | 21.24 / 19.45 | 30.63 / 28.85 | 20.71 / 18.93 | 22.05 / 20.27 | 17.59 / 15.81 | 20.92 / 19.14 |

## G: resources

`results/resources.csv` holds run times, real-time factors and peak RSS per process. Some jobs ran at the same time, so the rows cannot be added up to an elapsed time. The machine is recorded in `results/machine.json`. The older A, B, B2 and audio decoding records had no memory measurement. Separate measurements are in the `post-hoc_preparation_profile` rows. The B2 memory profile covers only the development episodes. The stop condition of the old B script was triggered, and its table was confirmed to be identical to the earlier one.

## H: older demos of the secondary comparison

`demo/index.html` compares six clips of two passages, with seed 0 chosen in advance. The clips are private, so the page has no sound in this repository. The typical passage was chosen among windows of sufficient length where the extra cuts gave a net benefit, by how close its error rate per unit was to that of the episode. The second passage shows one specific wrong cut. Measurements of the full passages are in `results/demo_selection.csv`.

The Premiere clips of the two microphones were rebuilt from the same raw intervals. The extra cuts of the model were applied to the channel of the microphone concerned, and the other channel was kept. Time that became empty was closed. The three versions of a passage share one gain and use 8 ms crossfades. Music and the broadcast mix are not included.
