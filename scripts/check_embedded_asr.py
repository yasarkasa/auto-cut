"""Compare verified historical exports to a fresh embedded worker run. No labels."""
import argparse
import csv
import json
import sys
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from podcast_cut_tr.recut import ROOT, MOTOR, recut, sha


def compare(name, source, reference, fresh, model, existing):
    old = json.loads((reference / "asr.json").read_text())
    before = reference / "words.json"
    assert sha(before) == old["transcript_sha256"]
    assert sha(source) == old["key"]["source_sha256"]
    assert sha(MOTOR) == old["key"]["motor_sha256"]
    if not existing:
        if fresh.exists():
            raise FileExistsError(f"Use a fresh directory: {fresh}")
        recut(source, fresh, model)
    assert sha(fresh / "mono.f32") == old["pcm_sha256"]
    after = fresh / "words.json"
    a, b = [json.loads(f.read_text())["words"] for f in (before, after)]
    def differences(*fields):
        return sum(x is None or y is None or any(x[k] != y[k] for k in fields)
                   for x, y in zip_longest(a, b))
    return dict(input=name, external_words=len(a), embedded_words=len(b),
                word_differences=differences("text"), time_differences=differences("start", "end"),
                external_sha256=sha(before), embedded_sha256=sha(after))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--example-reference", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--asr-model", type=Path)
    parser.add_argument("--existing", action="store_true", help="Compare completed worker directories")
    args = parser.parse_args()
    inputs = [("tipik", ROOT/"examples/tipik_ham.wav", args.example_reference),
              ("mecra4", ROOT/"data/raw/deploy/mecra4.wav", ROOT/"results/deploy/private/mecra4")]
    results = []
    for name, source, ref in inputs:
        row = compare(name, source, ref, args.work.resolve()/("new-"+name), args.asr_model, args.existing)
        print(row)
        results.append(row)
    with (ROOT/"results/deploy/asr_equivalence.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    if any(r["word_differences"] or r["time_differences"] for r in results):
        raise SystemExit("ASR mismatch")
