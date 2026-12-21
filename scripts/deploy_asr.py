"""Precompute the exact CLI transcription stage. Only deploy runs keep audit artifacts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from podcast_cut_tr.recut import recut,ROOT
R=ROOT/"results/deploy"
RAW=ROOT/"data/raw/deploy"
JOBS={"mecra4":RAW/"mecra4.wav","poser0":RAW/"poser0/ZOOM0665.WAV","poser2bonus":RAW/"poser2bonus/ZOOM0667.WAV"}
if __name__=="__main__":
    for ep,source in JOBS.items():
        print(ep,flush=True)
        recut(source,R/"private"/ep)

