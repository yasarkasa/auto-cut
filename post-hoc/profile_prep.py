"""Profile preprocessing only in a separate directory. No test labels or model evaluation."""
from pathlib import Path
import csv,json,subprocess,sys,time
home=Path(__file__).resolve().parents[1]
priv=home/"post-hoc/private/profile"
priv.mkdir(exist_ok=True,parents=True)
episodes=json.load(open(home/"configs/episodes.yaml"))
dur=json.load(open(home/"configs/episode_durations.json"))
def task(action):
    sys.path.insert(0,str(home/"scripts"))
    if action=="extract":
        import extract_premiere as x
        x.RAW=home/"data/raw"
        x.main()
    elif action=="candidate":
        import build_candidates as b
        b.main()
    elif action=="units_dev":
        import build_units as u
        u.ASR=home/"data/derived/asr"
        for ep,cfg in episodes.items():
            if cfg["split"]!="dev":continue
            data=u.edits_for(ep,cfg)
            rows=[]
            for sp in cfg["sources"]:
                records,_,_=u.units(ep,cfg,sp,data)
                rows.extend(records)
            u.summary(ep,rows)
    else:
        from extract_premiere import read_audio
        cfg=episodes[sys.argv[2]]
        pcm=read_audio(home/"data/raw"/cfg["folder"]/cfg["sources"][sys.argv[3]])[0]
        pcm.tofile(priv/"decode.f32")
def measure(stage,episode,speaker,seconds):
    t=time.perf_counter()
    p=subprocess.run(["/usr/bin/time","-l",sys.executable,"-B",str(Path(__file__).resolve()),stage,episode,speaker],
        text=True,capture_output=True,cwd=priv)
    dt=time.perf_counter()-t
    if p.returncode:
        # Task 1 B exits after saving its completed table under its legacy stop rule.
        if stage!="candidate" or not p.stderr.startswith("STOP: fewer than 30 reversions"):raise RuntimeError(p.stderr)
        report="results/data/candidate_stats.csv"
        assert (priv/report).read_bytes()==(home/report).read_bytes()
    peak=next(int(line.split()[0]) for line in p.stderr.splitlines() if "maximum resident set size" in line)
    return dict(stage=stage,episode=episode,speaker=speaker,audio_s=seconds,elapsed_s=dt,peak_rss_bytes=peak)
if len(sys.argv)>1:
    home=Path(__file__).resolve().parents[1]
    task(sys.argv[1])
else:
    rows=[]
    for stage in ("extract","candidate","units_dev"):
        rows.append(measure(stage,"dev123" if stage=="units_dev" else "all","both",
                   sum(t for ep,t in dur.items() if stage!="units_dev" or ep!="mecra4")))
        print(rows[-1],flush=True)
    for ep,cfg in episodes.items():
        for sp in cfg["sources"]:
            rows.append(measure("decode",ep,sp,cfg["raw_seconds"][sp]))
    with open("post-hoc/results/profile.csv","w") as f:
        w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)

