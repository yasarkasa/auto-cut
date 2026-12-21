# evaluation/: independent scorer (written by Claude)

Standard library only (Python ≥ 3.8). It never imports pipeline code. Copy this folder unchanged into the repository as `evaluation/`.

## Files the pipeline (Codex) must produce

| File | Content |
|---|---|
| `data/derived/units.jsonl` | `cand_id, episode, speaker, src_start_s, src_end_s, dur_s, label (0/1), ambiguous, in_content_cut, split` (one row per word or untranscribed voiced region) |
| `configs/episode_durations.json` | `{"<episode>": <raw duration in seconds>}`: the per-10-minute denominator |
| `data/derived/features/columns.json` | `{"<block>": [column names]}`. Text blocks must start with `text`. |
| `results/predictions/*.jsonl` | `cand_id, system_id, modalities, condition_id, seed, score, threshold, pred` (one row per candidate) |

## Commands

```sh
python3 -m unittest evaluation/test_scoring.py                     # hand-computed tests
python3 evaluation/check_leakage.py --candidates data/derived/units.jsonl \
    --feature-columns data/derived/features/columns.json --pred "results/predictions/*.jsonl"
python3 evaluation/score.py --candidates data/derived/units.jsonl \
    --durations configs/episode_durations.json --split test \
    --pred "results/predictions/*.jsonl" --out results/eval/ --boot 2000 --seed 0
```

## Definitions

- Task v2 (21 Dec): positive class = the editor removed the unit in the final edit (`label = 1`).
- `restore` = predicted cut, editor kept it. `recut` = predicted keep, editor cut it.
- `corrections_per_10min = (restore + recut) × 600 / total raw seconds of the scored episodes`.
- Cutback is scored like any other system: the pipeline writes `results/predictions/cutback_clean_0.jsonl` with `pred = 1` for units inside Cutback's removed intervals. The default reference is `cutback|clean|seed0`.
- 95% intervals: cluster bootstrap over 180 s source windows, resampled jointly for all systems, so the `diff_*` columns are paired differences against the reference.
- `mcnemar_p`: exact two-sided McNemar on per-candidate correctness against the reference.
- Candidates with `ambiguous` or `in_content_cut` set, or without a 0/1 label, are excluded.
- Every prediction run must cover every scored candidate, use `pred == (score >= threshold)`, and keep one threshold across the test split.

## Known limits

- Units are words from the transcript plus untranscribed voiced regions. Pause shortening is not scored here; report it separately.
- Bootstrap windows from the same episode are not independent. With a single test episode, intervals describe that episode only.
