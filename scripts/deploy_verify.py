"""Validate actual Premiere edits against published audio before using POSER labels."""
from deploy_asr import JOBS,R,RAW
import numpy as np
import soundfile as sf
import soxr,json
from extract_premiere import extract,align,envelope,rms,read_audio
from dev_data import csv_out,dump

def main():
    audit=[];selected=[]
    for ep,file in JOBS.items():
        if ep=="mecra4":continue
        release,=file.parent.glob("*.mp3")
        project,=file.parent.glob("*.prproj")
        wav,_=read_audio(file)
        y,sr=sf.read(release,dtype="float32",always_2d=True)
        pub=len(y)/sr
        target=rms(soxr.resample(y.mean(1),sr,16000))
        del y
        options=[]
        for meta,g in extract(project):
            seq=max(r["timeline_end_s"] for r in g)
            rows=[r for r in g if r["source"].casefold()==file.name.casefold()]
            if not rows:continue
            speech=envelope(rows,{rows[0]["source"]:wav},seq)
            stats=align(speech,target)
            row=dict(episode=ep,sequence=meta["sequence"],uid=meta["uid"],clips=len(rows),timeline_s=seq,
                     published_s=pub,delta_s=round(seq-pub,6),**stats)
            audit.append(row)
            if abs(seq-pub)<pub*.01:options.append((row,rows))
        best,rows=max(options,key=lambda pair:pair[0]["rms_corr"])
        print(best,flush=True)
        selected.append(best)
        dump(R/"private"/f"{ep}_clips.jsonl",rows)
    csv_out(R/"sequence_audit.csv",audit)
    csv_out(R/"final_sequence_check.csv",selected)
if __name__=="__main__":main()
