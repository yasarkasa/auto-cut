"""Post-hoc line-by-line audit of v0.2. No model imports or fitting."""
import collections, csv, gzip, hashlib, json, math, re, statistics as st, subprocess, sys, wave
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from reproduce import read, save, units, runs, usable, PUBLIC
D=Path("post-hoc/results/review")
L=[""]+Path("docs/report/REPORT-DRAFT.md").read_text().splitlines()
records=[]
def check(line,key,claim,value,source):
    claim=str(claim).replace("−","-").replace(",","").lstrip("+")
    rounded=Decimal(str(value)).quantize(Decimal(claim),rounding=ROUND_HALF_UP)
    records.append(dict(line=line,measure=key,reported=claim,recomputed=value,display=str(rounded),match=Decimal(claim)==rounded,source=source))
def fields(n):
    return re.findall(r"[+−-]?\d+(?:\.\d+)?",L[n].split("|",2)[2].replace(", "," ").replace(",",""))
def line(n,keys,values,src):
    vals=fields(n)
    assert len(vals)==len(keys)==len(values),(n,vals,keys,values)
    for k,v,c in zip(keys,values,vals):check(n,k,c,v,src)
def mean(rs,k):return st.mean(float(r[k]) for r in rs)
def grouped(p):
    out=collections.defaultdict(list)
    for r in read(p):
        if r["condition"]=="clean":out[r["system"]].append(r)
    return out
def select(rs,**match):
    one,=[r for r in rs if all(r[k]==v for k,v in match.items())]
    return one
def calc(s):return (mean(s,"restore")+mean(s,"recut"))*600/float(s[0]["seconds"])
def main():
    devsrc="results/eval/dev/dev123/scores_dev.csv"
    dev=grouped(devsrc)
    src="results/test/eval/all/scores_test.csv"
    test=grouped(src)
    ts="post-hoc/results/test.csv"
    meta=read(ts)
    for n,k in [(172,"early"),(173,"early_no_bert"),(174,"audio"),(175,"late"),(176,"early_no_ssl"),(177,"text"),(177,"text_lex_only"),(177,"rule_dur"),(178,"rule_filler")]:
        line(n,[k],[calc(dev[k])],devsrc)
    vsrc="results/version_comparison.csv"
    for v,claim in [("v1","98.2"),("v2","111.9")]:
        value=calc(grouped(f"results/{v}/eval/dev123/scores_dev.csv")["early"])
        assert abs(float(select(read(vsrc),system="early")["dev123_"+v])-value)<.005
        check(134,v,claim,value,vsrc)
    for n,k in [(186,"early"),(187,"audio"),(188,"early_no_bert"),(189,"late"),(190,"early_no_ssl"),(191,"text"),(191,"rule_dur"),(191,"text_lex_only"),(192,"rule_filler")]:
        row=select(meta,system=k,split="all")
        assert abs(calc(test[k])-float(row["cpm"]))<1e-9
        keys=["cpm","low","high"] if n<191 else ["cpm"]
        line(n,[k+" "+x for x in keys],[float(row[x]) for x in keys],ts)
    for ep,claims in [("mecra1",("70.8","71.5")),("mecra2",("96.4","77.1"))]:
        s=f"results/eval/dev/{ep}/scores_dev.csv"; m=grouped(s)
        for k,c in zip(["cutback","cutback+early"],claims):
            check(180,ep+" "+k,c,calc(m[k]),s)
        if ep=="mecra2":
            for key,c in [("accept_true",316),("recut",504)]:check(43,key,c,mean(m["cutback"],key),s)
            check(43,"cut units",820,sum(mean(m["cutback"],x) for x in ("accept_true","recut")),s)
            check(180,"negative intervals",5,sum(float(r["diff_cpm_ci_high"])<0 for r in m["cutback+early"]),s)
    for k,c in [("early","86.1"),("audio","88.8")]:check(194,k,c,calc(test[k][:1]),src)
    for k,rec,prec,auc,fp in [("early","58.7","89.5","0.882","117.6"),("audio","62.3","83.3","0.878","214.2")]:
        g=test[k];tp=mean(g,"accept_true");wrong=mean(g,"restore");missed=mean(g,"recut")
        for field,c,val in [("recall",rec,100*tp/(tp+missed)),("precision",prec,100*tp/(tp+wrong)),("auc",auc,mean(g,"auc")),("wrong",fp,wrong)]:
            check(198,k+" "+field,c,val,src)
        if k=="early":
            for key,c,v in [("cuts",1711,tp+missed),("tp","1004.8",tp),("fn","706.2",missed),("fp","117.6",wrong),("approx recall",59,100*tp/(tp+missed)),("approx precision",89,100*tp/(tp+wrong))]:
                check(197,key,c,v,ts)
    check(199,"agreement",98,100*mean(test["cutback"],"accuracy"),src)
    for n in (17,196):
        p="post-hoc/results/paired.csv";r=select(read(p),system="early",reference="audio",split="all")
        for k,c in zip(("difference","low","high"),("-3.7","-7.0","-0.6")):check(n,k,c,r[k],p)
    for k,c,v in [("early","86.4",calc(test["early"])),("none","179.3",(mean(test["early"],"accept_true")+mean(test["early"],"recut"))*600/float(test["early"][0]["seconds"])),("audio AUC","0.878",mean(test["audio"],"auc")),("early AUC","0.882",mean(test["early"],"auc"))]:
        check(17,k,c,v,src)
    fs="evaluation/results/test/fusion_gain.csv";g=read(fs)
    full=select(g,group="all")
    for k,c in [("early","135.4"),("audio","100.0")]:check(198,k+" wins",c,sum(float(full[k+"_right_"+b]) for b in ("cut","keep")),fs)
    for v,c in [("all","113.0"),("content","70.2"),("function","32.2")]:check(198,v+" veto",c,select(g,value=v)["early_right_keep"],fs)
    check(198,"Semih","0.4",select(g,value="Semih")["net_early"],fs)
    err="evaluation/results/test/error_breakdown.csv"
    for i,k in enumerate(["all","filler","function","content","voiced_region","<0.2s","0.2-0.5s","0.5-1s",">=1s","overlap","single"]):
        r=select(read(err),system="early",value=k)
        n,tp,fp,fn,cuts=[float(r[j]) for j in ("n","tp","fp","fn","editor_cuts")]
        line(i+240,[k+" "+x for x in ("n","cut","recall","precision","error")],[n,cuts*100/n,tp*100/cuts,tp*100/(tp+fp),(fp+fn)*100/n],err)
    for v,c in [("0","7.5"),("1","15.6")]:
        path="results/error_analysis/overlap.csv"
        r=select(read(path),system="early",scope="dev123",criterion="any",overlap=v)
        check(255,"overlap "+v,c,100*float(r["errors"])/int(r["n"]),path)
    # Word-level materials are private. Do not republish transcript rows.
    p=Path("evaluation/results/test/top_words.csv")
    if p.exists():
        for i,c in enumerate([63,33,16]):check(253,"rank "+str(i+1),c,read(p)[i]["count"],str(p))
    durs=json.loads(Path("configs/episode_durations.json").read_text())
    final="results/data/final_sequence_check.csv"
    for i,r in enumerate(read(final)):
        raw,pub=map(float,(durs[r["episode"]],r["published_s"]))
        for j,val in enumerate((raw,pub)):
            check(70+i,("raw","published")[j],re.findall(r"(\d+\.\d+) min",L[70+i])[j],val/60,final)
    check(81,"min MECRA RMS","0.999",min(float(t["rms_corr"]) for t in read(final)),final)
    check(81,"max absolute lag",0,max(abs(float(t["lag_s"])) for t in read(final)),final)
    for ep,c in zip(list(durs)[:3],[4,4,0]):
        p="results/data/candidate_stats.csv";check(85,ep,c,select(read(p),episode=ep)["reverted"],p)
    p="results/deploy/sequence_audit.csv"
    for ep,c in [("poser0","0.84"),("poser2bonus","0.80")]:
        check(81,ep,c,max(float(t["rms_corr"]) for t in read(p) if t["episode"]==ep),p)
    p="results/deploy/summary.csv"
    for i,r in enumerate(read(p)):
        if i:
            for j,field in enumerate(["raw_s","published_s"]):check(73+i,field,re.findall(r"(\d+\.\d+) min",L[73+i])[j],float(r[field])/60,p)
        tp=int(r["true_cut"])-int(r["fn"]);errors=int(r["fp"])+int(r["fn"])
        line(220+i,["cpm","low","high","f1","ratio"],[600*errors/float(r["raw_s"]),r["low"],r["high"],2*tp/(2*tp+errors),float(r["product_s"])/float(r["editor_s"])],p)
        if i:check(17,"length deviation "+r["episode"],6 if i==1 else 4,100*abs(float(r["ratio"])-1),p)
    p="results/deploy/pauses.csv"
    for v,c,d in [("raw",320,1200),("editor",140,320),("product",140,350)]:
        row=select(read(p),episode="mecra4",version=v)
        for k,a in [("p50_s",c),("p90_s",d)]:check(226,v+" "+k,a,1000*float(row[k]),p)
    samples=sorted(float(r["pause_s"]) for r in read("results/deploy/pause_samples.csv"))
    for k,q,c in [("target_s",.5,140),("upper_s",.9,300)]:
        z=q*(len(samples)-1);m=int(z);v=samples[m]+(samples[m+1]-samples[m])*(z-m)
        assert v==json.loads(Path("configs/pause.json").read_text())[k]
        check(130,k,c,v*1000,"configs/pause.json")
    p="results/deploy/demo.csv";demo=select(read(p),example="tipik",version="ham")
    for key,x in [("source_start",78*60+56),("source_end",79*60+56),("seconds",60)]:check(77,key,x,demo[key],p)
    p="results/resources.csv";asr=[r for r in read(p) if r["stage"]=="recut"]
    check(232,"tracks",8,len(asr),p)
    check(232,"recut RTF","0.038",mean(asr,"elapsed_s")/mean(asr,"audio_s"),p)
    p="post-hoc/results/resources.csv"
    for stage,c in [("audio_ssl","0.021"),("bert","0.006")]:
        row=select(read(p),stage=stage,phase="test")
        check(232,stage,c,float(row["elapsed_s"])/float(row["audio_s"]),p)
        if stage=="audio_ssl":check(232,"RSS GB","1.1",int(row["peak_rss_bytes"])/1e9,p)
    work=[json.loads(f.read_text()) for f in Path("results/deploy").glob("*/calisma.json")]
    for fn,c in [(min,"0.09"),(max,"0.16")]:check(232,"tool "+fn.__name__,c,fn(t["elapsed_s"]/t["source"]["seconds"] for t in work),"results/deploy/*/calisma.json")
    for t in work:
        check(130,t["input"]+" fade",10,t["crossfade_ms"],"results/deploy/*/calisma.json")
    check(232,"RAM GiB",24,json.loads(Path("post-hoc/results/machine.json").read_text())["ram_bytes"]/2**30,"post-hoc/results/machine.json")
    robust()
    # Repeated summary statements and protocol constants have separate evidence.
    for field,claim,v in [("approx precision",89,100*mean(test["early"],"accept_true")/(mean(test["early"],"accept_true")+mean(test["early"],"restore"))),
                            ("approx recall",59,100*mean(test["early"],"accept_true")/(mean(test["early"],"accept_true")+mean(test["early"],"recut")))]:
        check(17,field,claim,v,src)
    details=json.loads(Path("results/test/eval/all/clean/scores_test.meta.json").read_text())
    for key,claim in [("boot",2000),("window_s",180)]:
        check(159,key,claim,details[key],"results/test/eval/all/clean/scores_test.meta.json")
    plan=json.loads(Path("configs/frozen.json").read_text())
    for n in [128,130,145,151,162,194,228,236]:check(n,"primary seed count",5,len(plan["seeds"]),"configs/frozen.json")
    check(280,"first seed",0,min(plan["seeds"]),"configs/frozen.json")
    check(280,"last seed",4,max(plan["seeds"]),"configs/frozen.json")
    cols=json.loads(Path("results/v1/columns.json").read_text())
    for n,k,value in [(91,"audio_pros",10),(92,"text_lex",4),(140,"audio_pros",10),(143,"text_lex",4)]:
        check(n,k,value,len(cols[k]),"results/v1/columns.json")
    for group,rate in [("overlap","14.8"),("single","7.7"),("voiced_region","22.7")]:
        r=select(read(err),system="early",value=group)
        check(254 if group=="voiced_region" else 255,group,rate,100*(float(r["fp"])+float(r["fn"]))/int(r["n"]),err)
    check(263,"episodes",6,len(durs)+len([r for r in work if r["input"].startswith("ZOOM")]),"configs/episode_durations.json + deployment")
    check(263,"MECRA held out",1,len(details["episodes"]),"results/test/eval/all/clean/scores_test.meta.json")
    # Public reruns have no private word lists. Preserve the full author audit in that case.
    save(D/"numeric_audit.csv" if Path("evaluation/results/test/top_words.csv").exists() else Path("reproduction/numeric_public.csv"),records)
    print(len(records),"checks")
    for r in records:
        if not r["match"]:print(r)

def robust():
    p="post-hoc/results/conditions.csv"
    us=units("test")
    valid=[(i,u["label"]) for i,u in enumerate(us) if usable(u)]
    sec=json.loads(Path("configs/episode_durations.json").read_text())["mecra4"]
    for n,cond in enumerate(["clean","text_missing","text_small_asr","text_plain_whisper","text_shuffled","audio_noise_10db"],205):
        row=select(read(p),condition=cond,system="early",split="all")
        errs=[]
        if cond=="text_shuffled":
            width=(len(us)+7)//8
            for seed in range(5):
                payload=gzip.decompress((PUBLIC/f"shuffled/early_{seed}.bits.gz").read_bytes())
                assert len(payload)==100*width
                for ix in range(100):
                    bits=payload[width*ix:width*(ix+1)]
                    errs.append(sum(((bits[i//8]>>(i%8))&1)!=y for i,y in valid))
            check(209,"draws",100,len(errs)/5,p)
        else:
            for name,seed,values in runs("test",cond):
                if name=="early":
                    pred={i:v for i,_,_,v in values}
                    errs.append(sum(pred[i]!=y for i,y in valid))
        val=st.mean(errs)*600/sec
        assert abs(val-float(row["cpm"]))<1e-9
        if n==205:base=val
        line(n,["cpm"] if n==205 else ["cpm","delta"],[val] if n==205 else [val,val-base],p)
    for k,c in [("fp","4.4"),("fn","1496.6")]:check(257,k,c,row[k],p)
    check(257,"mean SNR",10,read("results/test/noise_check.csv")[0]["mean_db"],"results/test/noise_check.csv")

if __name__=="__main__":main()
