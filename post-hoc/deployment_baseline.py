"""Post-hoc reference values for the deployment recordings of report section 6.4.

Compares the full tool (five-model vote, no speech protection) with cutting nothing
and with the duration rule of duration_baseline.py. Its threshold comes from MECRA 1-3.
Windows, resamples and seed are those of scripts/reproduce.py. Standard library only.
Run from the repository root: python3 -B post-hoc/deployment_baseline.py
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reproduce import bootstrap, check, runs, save, units, usable, window_errors
from duration_baseline import tune

OUT = Path("post-hoc/results/deployment_baseline.csv")


def main():
    check()
    t = tune([u for u in units("dev") if usable(u)])
    rows = []
    for name in ("mecra4", "poser0", "poser2bonus"):
        us = units(name)
        seconds, = json.loads(Path(f"results/deploy/eval/{name}/duration.json").read_text()).values()
        (_, _, votes), = runs(name, "mono")
        fixed = lambda rule: window_errors(us, [(i, 0, 0, rule(u)) for i, u in enumerate(us)], seconds)
        w = dict(tool=window_errors(us, votes, seconds), none=fixed(lambda u: 0),
                 duration=fixed(lambda u: int(u["dur_s"] >= t)))
        for ref in ("none", "duration"):
            w["tool-" + ref] = [a - b for a, b in zip(w["tool"], w[ref])]
        for system, (value, low, high) in bootstrap(w, seconds).items():
            rows.append(dict(recording=name, system=system, threshold_s=t if system == "duration" else "",
                             cpm=round(value, 6), low=round(low, 6), high=round(high, 6)))
    save(OUT, rows)
    for r in rows: print(r)


if __name__ == "__main__":
    main()
