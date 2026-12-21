"""Development-only tests for thresholds, lexical context and isolation of held labels."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import train_v2 as model
from v2_core import train_target, target_map, apply_target
PRED = model.PRED
from dev_data import EPS, FEAT, DEV, OUT, rows, dump
from features import lexical, LEX


def test_labels():
    # Perturb every label of a synthetic held episode and run the actual nested
    # pipeline twice. Every decision and tuning choice on that fold must agree.
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        rng = np.random.default_rng(19)
        data = [dict(cand_id=f"{ep}_{i}",episode=ep,split="dev",label=int(i%4==0),
                     in_content_cut=False,ambiguous=False,text=f'word{i%8}')
                for ep in EPS for i in range(148)]
        (root/"cand_ids.json").write_text(json.dumps([r["cand_id"] for r in data]))
        dims = dict(audio_ssl=133,text_bert=132,audio_pros=10,text_lex=4)
        cols = {k:["duration","rms"] if k=="audio_pros" else [] for k in dims}
        (root/"columns.json").write_text(json.dumps(cols))
        for key,n in dims.items():
            x = rng.normal(size=(len(data),n))
            x[:,0] += np.array([r["label"] for r in data])
            np.save(root/f"{key}.npy", x)
        (root/"v2/clean").mkdir(parents=True)
        np.save(root/"v2/clean/text_token.npy",rng.normal(size=(len(data),132)))
        np.save(root/"rule_filler.npy",rng.integers(2,size=len(data)))
        dump(root/"cutback_clean_0.jsonl", [dict(cand_id=r["cand_id"],pred=int(i%5==0))
             for i,r in enumerate(data) if r["episode"] in EPS[:2]])

        def run():
            dump(root/"units_dev.jsonl",data)
            with patch.multiple(model, PRED=root, DEV=root, FEAT=root, LOG=root, SEEDS=[0],
                                runtime=lambda *args:None):
                model.main()
            preds = {p.name:[r for r in rows(p) if r["cand_id"].startswith("mecra2_")]
                     for p in root.glob("*_clean_0.jsonl")}
            params = [r for r in csv.DictReader((root/"fold_choices.csv").read_text().splitlines())
                      if r["held_out"]=="mecra2"]
            assert len(preds)==11 and len(params)==7
            return preds,params
        before = run()
        for r in data:
            if r["episode"]=="mecra2":
                r["label"] = 1-r["label"]
        assert before == run()
        print("PASS: flipping all held labels leaves all 11 decisions/scores and 7 fold choices unchanged")
        labels = np.array([1,0,1,1,0,0])
        keys = np.array(["a","b","a","b","a","unknown"])
        episodes = np.repeat(["A","B","C"],2)
        for keep in [np.arange(6)<2,np.arange(6)<4,np.arange(6)<6]:
            ref = train_target(keys[keep],episodes[keep],labels[keep])
            for i in range(keep.sum()):
                changed = labels[keep].copy()
                changed[i]=1-changed[i]
                assert ref[i]==train_target(keys[keep],episodes[keep],changed)[i]
        table=target_map(keys[:4],labels[:4])
        assert table["prior"]==.75 and table["rates"]["a"]==(2+20*.75)/22
        assert apply_target(table,["unknown",""])[0,0]==.75
        print("PASS: m=20 smoothing, prior fallback, no self-label in single and multi-episode fits")


def test_thresholds():
    rng = np.random.default_rng(7)
    for _ in range(200):
        probs = rng.integers(1,10,size=52)/10
        y = rng.integers(0,2,size=len(probs))
        errors, t = model.choose_threshold(probs,y)
        assert errors == ((probs>=t)!=y).sum()
        assert errors == min(((probs>=s)!=y).sum() for s in set(probs)|{1.})


def test_text():
    data = [dict(kind="word",text=t,src_start_s=i) for i,t in enumerate(["Bu","şey","bu","ŞEY"])]
    ctx = list(lexical(data))
    assert ctx[-1][1] == [True,True,True,False]
    data[-1]["src_start_s"] += 50
    later = list(lexical(data))
    assert later[-1][1] == [True,True,False,False] and later[-1][0] == ctx[-1][0]
    u = rows(DEV/"units_dev.jsonl")
    lex = np.load(FEAT/"text_lex.npy")
    assert np.isin(lex,[0,1]).all()
    assert np.array_equal(lex[:,LEX.index("is_untranscribed")],[r["kind"]=="voiced_gap" for r in u])


def verify_predictions():
    units = {r["cand_id"]:r for r in rows(DEV/"units_dev.jsonl")
             if not r["ambiguous"] and not r["in_content_cut"] and r["label"] in (0,1)}
    assert {r["episode"] for r in units.values()} == set(EPS)
    comparison = {k for k,r in units.items() if r["episode"] in EPS[:2]}
    cb = {r["cand_id"]:r["pred"] for r in rows(PRED/"cutback_clean_0.jsonl")}
    residual = {r["cand_id"] for r in rows(DEV/"units_residual.jsonl")}
    assert residual == {k for k,p in cb.items() if not p}
    assert not any(k.startswith("mecra3_") for k in cb)
    chosen = list(csv.DictReader((model.LOG/"fold_choices.csv").read_text().splitlines()))
    assert len(chosen)==len(model.SEEDS)*len(EPS)*(len(model.BLOCKS)+1)
    choices = {}
    for r in chosen:
        assert set(r["train"].split("|")) == set(EPS)-{r["held_out"]}
        choices[r["system"],int(r["seed"]),r["held_out"]] = float(r["threshold"])
    paths = sorted(PRED.glob("*.jsonl"))
    assert len(paths)==len(model.SEEDS)*(len(model.BLOCKS)+2)+3
    for path in paths:
        ps = rows(path)
        system = ps[0]["system_id"]
        expected = set(cb) if system=="cutback" else comparison if system=="cutback+early" else set(units)
        assert len(ps)==len(expected) and {p["cand_id"] for p in ps} == expected
        for p in ps:
            assert p["pred"] == int(p["score"]>=p["threshold"])
            if system not in ("cutback","rule_dur","rule_filler"):
                key = "early" if system=="cutback+early" else system
                assert p["threshold"]==choices[key,p["seed"],units[p["cand_id"]]["episode"]]
    for seed in model.SEEDS:
        early = {r["cand_id"]:r["pred"] for r in rows(PRED/f"early_clean_{seed}.jsonl")}
        for p in rows(PRED/f"cutback+early_clean_{seed}.jsonl"):
            k = p["cand_id"]
            assert p["pred"] == max(cb[k],early[k])
    return dict(folds=len(chosen),files=len(paths),scored_dev=len(units),comparison=len(comparison),
                residual=len(comparison & residual),status="PASS")


if __name__=="__main__":
    import sys
    if not __debug__:
        raise RuntimeError("Assertions required")
    if "--predictions" in sys.argv:
        report = verify_predictions()
        (model.LOG/"validation.json").write_text(json.dumps(report,indent=2)+"\n")
        print(report)
    else:
        test_text()
        test_thresholds()
        test_labels()
        print("PASS: lexical flags, threshold search, synthetic held-label inversion")

