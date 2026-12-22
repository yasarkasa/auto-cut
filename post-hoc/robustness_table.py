"""Recompute the robustness table of report section 6.3 from the public decisions.

The text_shuffled row is the mean of 100 permutations. Standard library only.
Run from the repository root: python3 -B post-hoc/robustness_table.py
"""
import gzip, json, statistics as st, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reproduce import PUBLIC, check, read, runs, units, usable

CONDITIONS = ("clean", "text_missing", "text_small_asr", "text_plain_whisper", "text_shuffled", "audio_noise_10db")


def decisions(condition, count):
    """Yield one decision list per seed, or per seed and permutation."""
    if condition != "text_shuffled":
        for name, _, values in runs("test", condition):
            if name == "early":
                yield {i: p for i, _, _, p in values}
        return
    width = (count + 7) // 8
    for seed in range(5):
        data = gzip.decompress((PUBLIC / f"shuffled/early_{seed}.bits.gz").read_bytes())
        for start in range(0, len(data), width):
            bits = data[start:start + width]
            yield [bits[i // 8] >> (i % 8) & 1 for i in range(count)]


def main():
    check()
    us = units("test")
    scored = [(i, u["label"]) for i, u in enumerate(us) if usable(u)]
    seconds = json.loads(Path("configs/episode_durations.json").read_text())["mecra4"]
    saved = {r["condition"]: float(r["cpm"]) for r in read("post-hoc/results/conditions.csv")
             if r["system"] == "early" and r["split"] == "all"}
    clean = None
    for condition in CONDITIONS:
        errors = [sum(pred[i] != y for i, y in scored) for pred in decisions(condition, len(us))]
        value = st.mean(errors) * 600 / seconds
        clean = value if clean is None else clean
        assert abs(value - saved[condition]) < 1e-9, condition
        print(f"{condition:20s} {value:8.2f} {value - clean:+8.2f}")


if __name__ == "__main__":
    main()
