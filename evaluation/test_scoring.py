#!/usr/bin/env python3
"""Hand-computed tests for the scorer and leakage checks. Run: python3 -m unittest evaluation/test_scoring.py"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_leakage as L  # noqa: E402
import score as S  # noqa: E402


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def cand(cid, ep, start, label, split="test", **kw):
    r = {"cand_id": cid, "episode": ep, "speaker": "A", "src_start_s": start,
         "src_end_s": start + 0.5, "dur_s": 0.5, "label": label,
         "ambiguous": False, "in_content_cut": False, "split": split}
    r.update(kw)
    return r


class ScorerHandComputed(unittest.TestCase):
    """600 s episode, 4 candidates: labels 1,1,0,0.
    Cutback accepts all: restore=2, recut=0 -> 2 corrections / 10 min.
    System X: preds 1,0,0,1 -> restore=1 (c4), recut=1 (c2) -> 2 / 10 min.
    System Y: preds 1,1,0,0 -> 0 / 10 min."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cands = [cand("c1", "E", 10, 1), cand("c2", "E", 200, 1),
                      cand("c3", "E", 400, 0), cand("c4", "E", 590, 0),
                      cand("amb", "E", 50, 1, ambiguous=True),
                      cand("dev1", "D", 5, 0, split="dev")]
        write_jsonl(os.path.join(self.d, "c.jsonl"), self.cands)
        with open(os.path.join(self.d, "dur.json"), "w") as f:
            json.dump({"E": 600, "D": 600}, f)
        def pred(sys_id, preds, scores):
            return [{"cand_id": c, "system_id": sys_id, "modalities": ["audio"],
                     "condition_id": "clean", "seed": 0, "score": s, "threshold": 0.5,
                     "pred": p} for c, p, s in zip(["c1", "c2", "c3", "c4"], preds, scores)]
        write_jsonl(os.path.join(self.d, "x.jsonl"), pred("X", [1, 0, 0, 1], [.9, .4, .1, .6]))
        write_jsonl(os.path.join(self.d, "y.jsonl"), pred("Y", [1, 1, 0, 0], [.9, .8, .2, .1]))

    def test_exclusions(self):
        c = S.load_candidates(os.path.join(self.d, "c.jsonl"), "test")
        self.assertEqual(sorted(c), ["c1", "c2", "c3", "c4"])

    def test_counts(self):
        c = S.load_candidates(os.path.join(self.d, "c.jsonl"), "test")
        labels = {k: v["label"] for k, v in c.items()}
        ids = sorted(c)
        cb = S.summarize(ids, labels, S.cutback_run(c), 600)
        self.assertEqual((cb["restore"], cb["recut"]), (2, 0))
        self.assertAlmostEqual(cb["corrections_per_10min"], 2.0)
        self.assertAlmostEqual(cb["balanced_accuracy"], 0.5)
        runs = S.load_predictions([os.path.join(self.d, "x.jsonl"),
                                   os.path.join(self.d, "y.jsonl")], c)
        x = S.summarize(ids, labels, runs[("X", "clean", 0)], 600)
        y = S.summarize(ids, labels, runs[("Y", "clean", 0)], 600)
        self.assertEqual((x["restore"], x["recut"], x["corrections_per_10min"]), (1, 1, 2.0))
        self.assertEqual((y["corrections"], y["accuracy"], y["f1_revert"]), (0, 1.0, 1.0))
        self.assertAlmostEqual(x["auc"], 0.75)  # pos {.9,.4} vs neg {.1,.6}: 3 of 4 pairs
        self.assertAlmostEqual(y["auc"], 1.0)
        self.assertAlmostEqual(x["f1_pos"], 0.5)   # tp=1 fp=1 fn=1
        self.assertAlmostEqual(cb["f1_pos"], 2 / 3)  # tp=2 fp=2 fn=0

    def test_mcnemar(self):
        c = S.load_candidates(os.path.join(self.d, "c.jsonl"), "test")
        labels = {k: v["label"] for k, v in c.items()}
        runs = S.load_predictions([os.path.join(self.d, "y.jsonl")], c)
        b, cc, p = S.mcnemar_exact(sorted(c), labels, runs[("Y", "clean", 0)], S.cutback_run(c))
        self.assertEqual((b, cc), (2, 0))
        self.assertAlmostEqual(p, 0.5)  # 2 * (1/4)

    def test_inconsistent_threshold_rejected(self):
        c = S.load_candidates(os.path.join(self.d, "c.jsonl"), "test")
        bad = os.path.join(self.d, "bad.jsonl")
        write_jsonl(bad, [{"cand_id": k, "system_id": "B", "score": 0.9, "threshold": 0.5,
                           "pred": 0} for k in c])
        with self.assertRaises(ValueError):
            S.load_predictions([bad], c)

    def test_missing_prediction_rejected(self):
        c = S.load_candidates(os.path.join(self.d, "c.jsonl"), "test")
        part = os.path.join(self.d, "part.jsonl")
        write_jsonl(part, [{"cand_id": "c1", "system_id": "P", "pred": 1}])
        with self.assertRaises(ValueError):
            S.load_predictions([part], c)

    def test_end_to_end_and_bootstrap(self):
        out = os.path.join(self.d, "out")
        S.main(["--candidates", os.path.join(self.d, "c.jsonl"), "--durations",
                os.path.join(self.d, "dur.json"), "--split", "test", "--pred",
                os.path.join(self.d, "x.jsonl"), os.path.join(self.d, "y.jsonl"), "--out", out, "--boot", "200", "--implicit-accept-all"])
        with open(os.path.join(out, "scores_test.csv")) as f:
            text = f.read()
        self.assertIn("accept_all,clean,0", text)
        self.assertIn("Y,clean,0", text)


class LeakageChecks(unittest.TestCase):
    def test_timing_columns_flagged(self):
        bad = L.check_text_columns({"text_lex": ["is_filler", "pause_before", "word_dur"],
                                    "text_bert": ["bert_0"], "audio_pros": ["dur_s"]})
        self.assertEqual(sorted(bad), ["text_lex:pause_before", "text_lex:word_dur"])

    def test_split_inside_episode_flagged(self):
        rows = [cand("a", "E", 0, 1, split="dev"), cand("b", "E", 9, 0, split="test")]
        self.assertTrue(L.check_split(rows))

    def test_threshold_must_be_frozen(self):
        preds = [{"cand_id": "a", "system_id": "S", "threshold": 0.5},
                 {"cand_id": "b", "system_id": "S", "threshold": 0.6}]
        self.assertTrue(L.check_thresholds(preds, {"a", "b"}))


if __name__ == "__main__":
    unittest.main()
