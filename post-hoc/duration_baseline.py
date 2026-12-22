"""Post-hoc reference system: cut every unit at least T seconds long.

Added after the test because the pre-registered duration rule (cut SHORT, quiet
units) collapsed to cutting nothing. T is chosen on MECRA 1-3 only, by the same
objective as the models (fewest wrong decisions). Public files, standard library.
Run from the repository root: python3 -B post-hoc/duration_baseline.py
"""
import json, statistics as st, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reproduce import bootstrap, check, runs, save, units, usable, window_errors

GRID = [round(0.20 + 0.01 * i, 2) for i in range(181)]
OUT = Path("post-hoc/results/duration_baseline.csv")


def errors(us, t):
    return sum((u["dur_s"] >= t) != bool(u["label"]) for u in us)


def tune(us):
    return min(GRID, key=lambda t: (errors(us, t), t))


def main():
    check()
    seconds = json.loads(Path("configs/episode_durations.json").read_text())
    dev = [u for u in units("dev") if usable(u)]
    rows, wrong, total = [], 0, 0.0
    for held in ("mecra1", "mecra2", "mecra3"):
        t = tune([u for u in dev if u["episode"] != held])
        val = [u for u in dev if u["episode"] == held]
        e = errors(val, t)
        wrong += e; total += seconds[held]
        rows.append(dict(scope="dev fold " + held, system="duration", threshold_s=t, tp="", fp="", fn="",
                         cpm=e * 600 / seconds[held], low="", high=""))
    rows.append(dict(scope="dev all folds", system="duration", threshold_s="", tp="", fp="", fn="",
                     cpm=wrong * 600 / total, low="", high=""))
    t = tune(dev)
    test = units("test"); sec = seconds["mecra4"]
    pred = [(i, 0.0, 0.0, int(u["dur_s"] >= t)) for i, u in enumerate(test)]
    err = defaultdict(list)
    for name, _, values in runs():
        if name in ("early", "audio"):
            err[name].append(window_errors(test, values, sec))
    w = {k: [st.mean(v) for v in zip(*seq)] for k, seq in err.items()}
    w["duration"] = window_errors(test, pred, sec)
    w["early-duration"] = [a - b for a, b in zip(w["early"], w["duration"])]
    w["audio-duration"] = [a - b for a, b in zip(w["audio"], w["duration"])]
    res = bootstrap(w, sec)
    ok = [(u, p[3]) for u, p in zip(test, pred) if usable(u)]
    tp = sum(1 for u, p in ok if p and u["label"]); fp = sum(1 for u, p in ok if p and not u["label"])
    fn = sum(1 for u, p in ok if not p and u["label"])
    for key in ("duration", "early", "audio", "early-duration", "audio-duration"):
        v, lo, hi = res[key]; own = key == "duration"
        rows.append(dict(scope="test mecra4", system=key, threshold_s=t if own else "", tp=tp if own else "",
                         fp=fp if own else "", fn=fn if own else "", cpm=v, low=lo, high=hi))
    # The same comparison without units of one second or longer (see report 6.6).
    short = lambda u: usable(u) and u["dur_s"] < 1
    e = sum(p[3] != u["label"] for u, p in zip(test, pred) if short(u))
    rows.append(dict(scope="test mecra4 under 1 s", system="duration", threshold_s=t, tp="", fp="", fn="",
                     cpm=e * 600 / sec, low="", high=""))
    save(OUT, rows)
    for r in rows: print(r)


if __name__ == "__main__":
    main()
