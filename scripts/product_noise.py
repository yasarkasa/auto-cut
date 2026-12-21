"""Post-hoc product warning. No cut labels or test audio used for calibration."""
import json
import sys
from pathlib import Path
from collections import defaultdict
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from podcast_cut_tr.noise import contrasts, estimate_input, warning
from podcast_cut_tr.recut import save
from dev_data import csv_out, rows
from noise_dev import windows
from deploy_asr import JOBS


def main():
    data = rows(ROOT/"data/derived/dev/units_dev.jsonl")
    scores = []
    noisy = defaultdict(list)
    # Reuse the exact seeded 10 dB windows, in the exact development order.
    for u, (wave, _, _, _, _) in zip(data, windows(data), strict=True):
        noisy[(u["episode"], u["speaker"])].extend(contrasts(wave))

    def add(ep, mic, condition, db):
        scores.append(dict(episode=ep, mic=mic, condition=condition, contrast_db=db))

    episodes = json.loads((ROOT/"configs/episodes.yaml").read_text())
    for (ep, sp), values in sorted(noisy.items()):
        assert ep in {"mecra1", "mecra2", "mecra3"}
        cfg = episodes[ep]
        add(ep, sp, "original", estimate_input(ROOT/"data/raw"/cfg["folder"]/cfg["sources"][sp]))
        add(ep, sp, "audio_noise_10db", float(np.median(values)))
    for ep in ("poser0", "poser2bonus"):
        add(ep, "mix", "original", estimate_input(JOBS[ep]))
    clean_min = min(r["contrast_db"] for r in scores if r["condition"] == "original")
    noise_max = max(r["contrast_db"] for r in scores if r["condition"] != "original")
    threshold = (clean_min + noise_max)/2
    for row in scores:
        row.update(threshold_db=threshold, warning=bool(warning(row["contrast_db"], threshold)))
        print(row)
    if clean_min <= noise_max:
        raise ValueError("No separating threshold")
    csv_out(ROOT/"results/deploy/noise_estimate.csv", scores)
    save(ROOT/"configs/noise.json", dict(scope="post-hoc product warning", threshold_db=threshold,
         rule="Warn below the midpoint of minimum original and maximum noisy median contrasts.",
         proxy="At native rate, median over 1 s blocks of 10 log10(mean strongest / mean weakest decile of 20 ms frame powers).",
         sources="Original MECRA 1–3 microphones and POSER mixes, exact development 10 dB windows."))


if __name__ == "__main__":
    main()
