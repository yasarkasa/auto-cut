#!/usr/bin/env python3
"""Independent error breakdown of the held-out test predictions (standard library only).

Reads the frozen test predictions and the test units, and writes:
  <out>/error_breakdown.csv   errors per system, grouped by unit kind, word class,
                               duration, speaker, overlap and adjacent repetition
  <out>/fusion_gain.csv       units where early and audio disagree (seed-wise), by group
  <out>/top_words.csv         most frequent missed and wrongly cut words (seed 0)
  <out>/listen_list.csv       timestamped examples for listening (seed 0, early)

Scored population: units with a 0/1 label, not ambiguous, not inside content cuts
(the same population as evaluation/score.py).
"""
import argparse, csv, json, os
from collections import Counter, defaultdict

FILLERS = {"eee", "ee", "eh", "ıı", "ı", "ii", "aa", "hmm", "hm", "mm", "şey", "hani",
           "işte", "yani", "ıım", "eem", "öö", "ım"}
FUNCTION = {"ve", "bir", "bu", "o", "da", "de", "ki", "ne", "şu", "ama", "çünkü",
            "gibi", "için", "ile", "mi", "mı", "mu", "mü", "çok", "daha", "en", "her"}


def norm(w):
    return w.lower().strip(".,!?;:…\"'()-").replace("İ", "i")


def load_units(path):
    units = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            u = json.loads(line)
            if u["label"] in (0, 1) and not u["ambiguous"] and not u["in_content_cut"]:
                units.append(u)
    return units


def annotate(units, all_units):
    # overlap with the other speaker's word/voiced units (any temporal overlap)
    by_spk = defaultdict(list)
    for u in all_units:
        by_spk[u["speaker"]].append((u["src_start_s"], u["src_end_s"]))
    for k in by_spk:
        by_spk[k].sort()
    import bisect
    starts = {k: [s for s, _ in v] for k, v in by_spk.items()}
    prev_text = {}
    for u in sorted(all_units, key=lambda x: (x["speaker"], x["src_start_s"])):
        if u["kind"] == "word":
            w = norm(u["text"])
            u["_rep"] = (w != "" and prev_text.get(u["speaker"]) == w)
            prev_text[u["speaker"]] = w
        else:
            u["_rep"] = False
    for u in units:
        ov = False
        for k, iv in by_spk.items():
            if k == u["speaker"]:
                continue
            i = bisect.bisect_left(starts[k], u["src_end_s"])
            j = i - 1
            while j >= 0 and j > i - 50:
                s, e = iv[j]
                if e > u["src_start_s"] and s < u["src_end_s"]:
                    ov = True
                    break
                j -= 1
            if ov:
                break
        u["_overlap"] = ov
        if u["kind"] != "word":
            u["_class"] = "voiced_region"
        else:
            w = norm(u["text"])
            u["_class"] = "filler" if w in FILLERS else ("function" if w in FUNCTION else "content")
        d = u["dur_s"]
        u["_dur"] = "<0.2s" if d < 0.2 else ("0.2-0.5s" if d < 0.5 else ("0.5-1s" if d < 1 else ">=1s"))


def load_preds(pred_dir, system, seed):
    p = os.path.join(pred_dir, f"{system}_clean_{seed}.jsonl")
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            out[r["cand_id"]] = (int(r["pred"]), float(r["score"]))
    return out


GROUPS = [("all", lambda u: "all"), ("kind", lambda u: u["kind"]), ("class", lambda u: u["_class"]),
          ("duration", lambda u: u["_dur"]), ("speaker", lambda u: u["speaker"]),
          ("overlap", lambda u: "overlap" if u["_overlap"] else "single"),
          ("adjacent_repeat", lambda u: "repeat" if u["_rep"] else "no_repeat")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", required=True)
    ap.add_argument("--pred-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--systems", default="early,audio,early_no_bert,early_no_ssl,late")
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    all_units = [json.loads(l) for l in open(a.units, encoding="utf-8")]
    units = [u for u in all_units if u["label"] in (0, 1) and not u["ambiguous"] and not u["in_content_cut"]]
    annotate(units, all_units)
    systems = a.systems.split(",")
    preds = {(s, k): load_preds(a.pred_dir, s, k) for s in systems for k in range(a.seeds)}
    for (s, k), p in preds.items():
        missing = [u["cand_id"] for u in units if u["cand_id"] not in p]
        assert not missing, f"{s} seed {k}: {len(missing)} units without prediction"

    rows = []
    for gname, gf in GROUPS:
        groups = defaultdict(list)
        for u in units:
            groups[gf(u)].append(u)
        for gval, us in sorted(groups.items()):
            n = len(us); cuts = sum(u["label"] for u in us)
            for s in systems:
                tp = fp = fn = 0
                for k in range(a.seeds):
                    p = preds[(s, k)]
                    for u in us:
                        y = u["label"]; yh = p[u["cand_id"]][0]
                        tp += y and yh; fp += (not y) and yh; fn += y and (not yh)
                tp /= a.seeds; fp /= a.seeds; fn /= a.seeds
                rows.append(dict(group=gname, value=gval, system=s, n=n, editor_cuts=cuts,
                                 cut_rate=round(cuts / n, 4), tp=tp, fp=fp, fn=fn,
                                 recall=round(tp / cuts, 4) if cuts else "",
                                 precision=round(tp / (tp + fp), 4) if tp + fp else "",
                                 error_rate=round((fp + fn) / n, 4)))
    with open(os.path.join(a.out, "error_breakdown.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # fusion gain: where early and audio disagree, who is right
    if "early" in systems and "audio" in systems:
        frows = []
        for gname, gf in GROUPS:
            acc = defaultdict(lambda: Counter())
            for k in range(a.seeds):
                pe, pa = preds[("early", k)], preds[("audio", k)]
                for u in units:
                    e, au = pe[u["cand_id"]][0], pa[u["cand_id"]][0]
                    if e == au:
                        continue
                    y = u["label"]
                    c = acc[gf(u)]
                    if e == y:
                        c["early_right_" + ("cut" if y else "keep")] += 1
                    else:
                        c["audio_right_" + ("cut" if y else "keep")] += 1
            for gval, c in sorted(acc.items()):
                er = c["early_right_cut"] + c["early_right_keep"]
                ar = c["audio_right_cut"] + c["audio_right_keep"]
                frows.append(dict(group=gname, value=gval,
                                  early_right_keep=c["early_right_keep"] / a.seeds,
                                  early_right_cut=c["early_right_cut"] / a.seeds,
                                  audio_right_keep=c["audio_right_keep"] / a.seeds,
                                  audio_right_cut=c["audio_right_cut"] / a.seeds,
                                  net_early=(er - ar) / a.seeds))
        with open(os.path.join(a.out, "fusion_gain.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(frows[0])); w.writeheader(); w.writerows(frows)

    # top words and listening list (seed 0, early)
    p = preds[("early", 0)]
    missed, wrong = Counter(), Counter()
    fnl, fpl = [], []
    for u in units:
        yh, sc = p[u["cand_id"]]
        key = norm(u["text"]) if u["kind"] == "word" else "<voiced region>"
        if u["label"] == 1 and not yh:
            missed[key] += 1; fnl.append((sc, u))
        if u["label"] == 0 and yh:
            wrong[key] += 1; fpl.append((sc, u))
    with open(os.path.join(a.out, "top_words.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["error", "token", "count"])
        for t, c in missed.most_common(20): w.writerow(["missed_cut", t, c])
        for t, c in wrong.most_common(20): w.writerow(["wrong_cut", t, c])

    def ctx(u):
        same = [v for v in all_units if v["speaker"] == u["speaker"] and v["kind"] == "word"
                and abs(v["src_start_s"] - u["src_start_s"]) < 3.0]
        same.sort(key=lambda v: v["src_start_s"])
        return " ".join(("[" + v["text"] + "]") if v["cand_id"] == u["cand_id"] else v["text"] for v in same)

    picks = []
    fpl.sort(key=lambda x: -x[0]); fnl.sort(key=lambda x: x[0])
    for tag, lst in (("wrong_cut_confident", fpl), ("missed_cut_confident", fnl)):
        seen = []
        for sc, u in lst:
            if any(abs(u["src_start_s"] - t) < 60 for t in seen):
                continue
            seen.append(u["src_start_s"]); picks.append((tag, sc, u))
            if len(seen) == 4:
                break
    ov = [(sc, u) for sc, u in fpl if u["_overlap"]]
    for sc, u in ov[:2]:
        picks.append(("wrong_cut_overlap", sc, u))
    with open(os.path.join(a.out, "listen_list.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["type", "speaker_track", "start_mmss", "start_s", "dur_s", "kind", "text", "score", "context"])
        for tag, sc, u in picks:
            s = u["src_start_s"]
            w.writerow([tag, u["speaker"], f"{int(s // 60)}:{s % 60:04.1f}", s, u["dur_s"], u["kind"],
                        u["text"], round(sc, 3), ctx(u)])
    print("units", len(units), "systems", systems, "-> written to", a.out)


if __name__ == "__main__":
    main()
