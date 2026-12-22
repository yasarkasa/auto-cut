"""Rebuild and describe the listening example of report section 6.7.

Applies the saved cut list to the public raw excerpt with the renderer of the tool,
checks that the result equals examples/listening_tool.wav, and counts the scored units
of the passage. The cut list is the slice of the full-episode run with speech protection.
Needs NumPy and SoundFile. Run from the repository root:
python3 -B post-hoc/listening_example.py
"""
import csv, importlib.util, sys, tempfile
from pathlib import Path
import numpy as np, soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reproduce import check, runs, save, units

RAW, TOOL, CUTS = (Path("examples") / n for n in ("listening_raw.wav", "listening_tool.wav", "listening_cuts.csv"))
START = 1135.82  # position of the excerpt in MECRA 4, seconds
OUT = Path("post-hoc/results/listening_example.csv")


def renderer():
    # Load the module directly: importing the package needs the Mac dependencies.
    spec = importlib.util.spec_from_file_location("render", "autocut/render.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module.render


def main():
    check()
    info = sf.info(str(RAW)); total, rate = info.frames, info.samplerate
    cuts = [(int(r["start_frame"]), int(r["end_frame"])) for r in csv.DictReader(CUTS.open())]
    kept, cursor = [], 0
    for a, b in cuts:
        assert cursor <= a < b <= total
        if a > cursor: kept.append((cursor, a))
        cursor = b
    if cursor < total: kept.append((cursor, total))
    with tempfile.TemporaryDirectory() as d:
        made = Path(d) / "out.wav"
        renderer()(str(RAW), str(made), kept, rate)
        a, b = (sf.read(str(p), dtype="int32")[0] for p in (made, TOOL))
    assert len(a) == len(b) and np.abs(a.astype("int64") - b).max() <= 256, "output differs"  # one 24-bit step
    end = START + total / rate
    us = units("mecra4")
    (_, _, votes), = runs("mecra4", "mono")
    rows = [(u, v[3]) for u, v in zip(us, votes) if u["src_start_s"] >= START - .05 and u["src_end_s"] <= end + .05]
    scored = [(u["label"], p) for u, p in rows if u["label"] is not None and not u["in_content_cut"]]
    record = dict(source_start_s=START, source_end_s=round(end, 2), raw_s=round(total / rate, 2),
                  tool_s=round(len(b) / rate, 2), cut_spans=len(cuts), units=len(rows), scored=len(scored),
                  ambiguous=sum(u["ambiguous"] for u, _ in rows), editor_cuts=sum(l for l, _ in scored),
                  wrong_cuts=sum(p and not l for l, p in scored), missed_cuts=sum(l and not p for l, p in scored))
    save(OUT, [record])
    print(record)


if __name__ == "__main__":
    main()
