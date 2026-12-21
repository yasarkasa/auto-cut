# Public scoring inputs

The five JSONL tables use the same eleven fields. `cand_id` identifies the unit. `episode`, `speaker` and `split` identify the recording and evaluation group. `src_start_s`, `src_end_s` and `dur_s` are seconds on the raw recording. `kind` distinguishes a word from a voiced gap. `label` is 1 for cut, 0 for kept and null for excluded units. The flags `ambiguous` and `in_content_cut` mark the exclusions. No token or transcript context is included.

| Table | Population |
|---|---|
| units_dev.jsonl | MECRA 1–3, separate microphones, out-of-fold predictions |
| units_test.jsonl | Original MECRA 4 held-out evaluation on separate microphones |
| units_mecra4.jsonl | MECRA 4 deployment mix, post-hoc |
| units_poser0.jsonl | POSER 0 deployment |
| units_poser2bonus.jsonl | POSER 2+1 bonus deployment |

Each gzip JSON file under `predictions/<table>/<condition>` contains `[[system, condition, seed], records]`. Each numeric record is `[zero_based_unit_row, score, threshold, decision]`. Keep the unit order intact. Dev Cutback files only cover MECRA 1–2. Deployment seed 0 identifies one five-vote output. The score is its positive vote fraction. All other learned systems have five per-seed probability files.

For the 100 test shuffles, `predictions/test/text_shuffled` holds draw zero. The gzip streams under `shuffled` store all 100 decision vectors in draw order, little-endian bits within each byte, zero padding up to the next byte per draw. The original probability arrays for every shuffle are private. Decisions suffice for correction counts. [review_numbers.py](../../post-hoc/review_numbers.py) reads the packed decisions directly.

`SHA256SUMS` covers all unit and prediction inputs. [reproduce.py](../../scripts/reproduce.py) verifies them, expands scorer records in the ignored reproduction directory and invokes the independent CLI. The local export script requires the private working files. It is unnecessary for public scoring.
