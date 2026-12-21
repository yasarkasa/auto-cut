"""Recut Türkçe single mixed-channel adapter. No project or speaker hints."""
import hashlib, json, os, subprocess, time, resource
from pathlib import Path
import numpy as np
import soundfile as sf
import soxr

ROOT=Path(__file__).resolve().parents[1]
ENGINE=Path.home()/"Documents/ChatGPT/Sinema Kariyeri/Recut Türkçe/Kaynak"
MOTOR=ENGINE/"motor/transkript.py"
TURBO=Path.home()/"Library/Application Support/Recut Türkçe/Model/whisper-large-v3-turbo"
PYTHON=ENGINE/"build/python/bin/python3.12"

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def save(path,obj):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    tmp.replace(path)

def decode(source,pcm):
    with sf.SoundFile(source) as audio, pcm.open("wb") as stream:
        if not audio.frames or audio.format not in ("WAV","WAVEX","RF64"):
            raise ValueError("Boş veya geçersiz WAV")
        sr=audio.samplerate
        filt=soxr.ResampleStream(sr,16000,1,dtype="float32",quality="HQ") if sr!=16000 else None
        for block in audio.blocks(blocksize=sr*20,dtype="float32",always_2d=True):
            mono=block.mean(1)
            if not np.isfinite(mono).all():raise ValueError("Geçersiz ses örneği")
            if filt:mono=filt.resample_chunk(mono,last=audio.tell()==audio.frames)
            mono.tofile(stream)
        return dict(rate=sr,channels=audio.channels,frames=audio.frames,seconds=audio.frames/sr,subtype=audio.subtype)

def call(cmd,work,stage,env=None,silent_ok=False):
    log=work/(stage+".log")
    start=time.perf_counter()
    print(stage,flush=True)
    with log.open("w") as f:
        with subprocess.Popen(["/usr/bin/time","-l",*cmd],cwd=work,env=env,stdout=f,stderr=f,stdin=subprocess.PIPE) as p:
            code=p.wait()
    logtext=log.read_text()
    silent=bool(silent_ok and code==3 and "konusma_yok" in logtext)
    if code and not silent:raise RuntimeError(stage+"\n"+logtext[-3500:])
    rss=next(int(s.split()[0]) for s in logtext.splitlines() if "maximum resident set size" in s)
    return dict(stage=stage,elapsed_s=time.perf_counter()-start,peak_rss_bytes=rss),silent

def recut(source,work):
    work.mkdir(exist_ok=True,parents=True)
    pcm=work/"mono.f32"
    transcript=work/"words.json"
    meta=work/"asr.json"
    started=time.perf_counter()
    key=dict(source_sha256=sha(source),motor_sha256=sha(MOTOR),adapter_sha256=sha(Path(__file__)),
             model_sha256=sha(TURBO/"config.json"))
    if meta.exists():
        prior=json.loads(meta.read_text())
        if prior["key"]!=key or sha(transcript)!=prior["transcript_sha256"] or sha(pcm)!=prior["pcm_sha256"]:
            raise ValueError("Döküm önbelleği girdiyle uyuşmuyor")
        return prior
    info=decode(source,pcm)
    records=[dict(stage="decode",elapsed_s=time.perf_counter()-started,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)]
    env=dict(os.environ,HF_HUB_OFFLINE="1",HF_HOME=str(work/"hf"),TOKENIZERS_PARALLELISM="false")
    base=work/"base.json"
    command=[PYTHON,"-I","-B",MOTOR]
    first=work/("first-"+key["source_sha256"]+".json")
    row,silent=call([*command,pcm,TURBO,base,first,"--sessizligi-at"],work,"recut",env,True)
    records.append(row)
    if silent:
        save(transcript,dict(words=[],duration=info["seconds"]))
    else:
        row,_=call([*command,"--dolgu",pcm,base,transcript],work,"fillers",env)
        records.append(row)
    data=json.loads(transcript.read_text())
    if abs(data["duration"]-info["seconds"])>.001:raise ValueError("Döküm süresi uyuşmuyor")
    report=dict(key=key,source=info,records=records,words=len(data["words"]),transcript_sha256=sha(transcript),pcm_sha256=sha(pcm))
    save(meta,report)
    print("words",report["words"],flush=True)
    return report
