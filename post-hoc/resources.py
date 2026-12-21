"""Preserve original timings. Separate historical, test and post-hoc measurements."""
import csv,json,subprocess,sys,platform,hashlib
from pathlib import Path
R=Path("post-hoc/results")
def system(key): return subprocess.check_output(["sysctl","-n",key],text=True).strip()
hw=dict(cpu=system("machdep.cpu.brand_string"),ram_bytes=int(system("hw.memsize")),
    logical_cpu=int(system("hw.logicalcpu")),arch=platform.machine(),macOS=platform.mac_ver()[0],
    python=platform.python_version(),rss="Darwin process high water mark in bytes, excludes separate GPU allocations",
    tag=subprocess.check_output(["git","rev-parse","pre-test-freeze"],text=True).strip())
(R/"machine.json").write_text(json.dumps(hw,indent=2))
dur=json.load(open("configs/episode_durations.json"))
dev=sum(v for k,v in dur.items() if k!="mecra4")
out=[]
def add(path,phase,default="dev123",seconds=dev):
    with path.open() as f: rows=list(csv.DictReader(f))
    for row in rows:
        stage=row.get("stage",path.name.split("_runtime")[0])
        sec=float(row.get("audio_s",seconds))
        dt=float(row["elapsed_s"])
        rss=row.get("peak_rss_bytes",row.get("rss_bytes",""))
        ep="dev123" if stage=="dev_aux_fit" else row.get("episode",default)
        origin=path
        if phase=="test" and stage.startswith(("leakage_","score_")):
            origin=Path("results/test/logs")/(stage+".log")
            rss=next(int(line.split()[0]) for line in origin.read_text().splitlines() if "maximum resident set size" in line)
        out.append(dict(phase=phase,stage=stage,episode=ep,speaker=row.get("speaker","both"),audio_s=round(sec,4),
              elapsed_s=round(dt,5),rtf=round(dt/sec,8),peak_rss_bytes=rss,
              peak_MiB=round(int(rss)/2**20,2) if rss else "",machine=hw["cpu"],os=hw["macOS"],source=str(origin)))
for path in sorted(Path("results/data").glob("*_runtime.csv")):add(path,"original","all",sum(dur.values()))
add(Path("results/resources.csv"),"asr")
add(Path("results/resources_de.csv"),"dev_v1")
for path in sorted(Path("results/v2").glob("*_runtime.csv")):add(path,"dev_v2_and_freeze")
for path in sorted(Path("results/test/resources").glob("*.csv")):add(path,"dev_aux" if path.stem=="dev_aux_fit" else "test")
add(R/"profile.csv","post-hoc_preparation_profile")
for stage in ("demo","tables"):add(R/(stage+"_time.csv"),"post-hoc","mecra4")
with (R/"resources.csv").open("w") as f:
    w=csv.DictWriter(f,out[0].keys());w.writeheader();w.writerows(out)
print(hw)
for r in out:
    if r["stage"] in ("inference_all_conditions","demo","score_all_clean","score_residual_clean","noise_ssl","labels","bert","audio_ssl") and r["episode"]=="mecra4":
        print(r["stage"],r["elapsed_s"],r["rtf"],r["peak_MiB"])
print("Stage measurements",len(out))
print("Original rows with no recorded peak RSS",sorted(set(r["stage"] for r in out if not r["peak_MiB"])))
print("Max MECRA4 RSS",max((r["peak_MiB"],r["stage"],r["speaker"]) for r in out if r["episode"]=="mecra4" and r["peak_MiB"]))

