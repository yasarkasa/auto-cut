import numpy as np, json
from pathlib import Path
def rows(path):
    with open(path) as f: return list(map(json.loads,f))
cfg=json.load(open("configs/episodes.yaml"))["mecra4"]
units=rows("data/derived/test/units_all.jsonl")
edits=rows("data/derived/edits/mecra4.jsonl")
def get(name):
    return np.array([r["pred"] for r in rows(f"results/test/predictions/clean/{name}_clean_0.jsonl")])
cb=get("cutback")
p=get("cutback+early")
y=np.array([r["label"] if r["label"] is not None else -1 for r in units])
s=np.array([r["speaker"] for r in units])
a=np.array([r["src_start_s"] for r in units])
b=np.array([r["src_end_s"] for r in units])
word=np.array([r["kind"]=="word" for r in units])
speakers=list(cfg["sources"])
def clips(seq):
    return sorted([(r["timeline_start_s"],r["timeline_end_s"],r["src_start_s"],r["src_end_s"],sp)
     for sp,src in cfg["sources"].items() for r in edits if r["source"]==src and all(r[k]==v for k,v in cfg[seq].items())])
rough=clips("roughcut")
final=clips("final")
def others(i):
    return np.where((s!=s[i]) & (b>a[i]) & (a<b[i]) & word)[0]
if __name__=="__main__":
    for name,data in [("rough",rough),("final",final)]:
        print(name,len(data),sum(1 for i in range(1,len(data)) if data[i][0]<data[i-1][1]),"overlapping clips")
    for k in (0,1):
        ids=np.flatnonzero((cb==0)&(p==1)&(y==k))
        print("label",k,"extra",len(ids),"word",word[ids].sum())
        matches=[]
        for i in ids:
            for j in others(i):
                overlap=min(b[i],b[j])-max(a[i],a[j])
                if overlap>.1:matches.append([int(word[i]),int(cb[j]==0),round(float(overlap),3),int(i),units[i]["text"],units[j]["text"],int(y[j]),float(a[i])])
        print(len(matches),sorted(matches,reverse=True)[:10])
    print("missed overlap")
    print(sorted([(round(float(min(b[i],b[j])-max(a[i],a[j])),3),int(i),units[i]["text"],units[j]["text"],int(y[j]),int(cb[j]),float(a[i])) for i in np.flatnonzero((p==0)&(y==1)&word) for j in others(i)],reverse=True)[:10])
