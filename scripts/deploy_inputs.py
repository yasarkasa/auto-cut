"""Copy POSER source material and make an aligned mono mix of the two MECRA mics."""
import json,shutil
from pathlib import Path
import numpy as np
import soundfile as sf

base=Path.home()/"Documents/Sinekedi/POSER"
raw=Path("data/raw/deploy")
for ep,num,title in [("poser0","0665","Poser 0"),("poser2bonus","0667","Poser 2 Bonus")]:
    folder=raw/ep
    folder.mkdir(exist_ok=True,parents=True)
    source,=(base/"POSER Kurgu").glob(f"*/ZOOM{num}.WAV")
    project,=source.parent.glob("*.prproj")
    for path in [source,project,base/"POSER Final Cut"/f"{title} (Ses).mp3"]:
        if not (folder/path.name).exists():shutil.copyfile(path,folder/path.name)
    print(ep,sf.info(folder/source.name),sf.info(folder/f"{title} (Ses).mp3"),flush=True)
cfg=json.load(open("configs/episodes.yaml"))["mecra4"]
root=Path("data/raw")/cfg["folder"]
tracks=[sf.SoundFile(root/file) for file in cfg["sources"].values()]
assert {t.samplerate for t in tracks}=={48000}
out=raw/"mecra4.wav"
with sf.SoundFile(out,"w",samplerate=48000,channels=1,subtype="PCM_24") as dest:
    while True:
        chunks=[t.read(480000,dtype="float32",always_2d=True).mean(1) for t in tracks]
        length=max(map(len,chunks))
        if not length:break
        signal=np.zeros(length,np.float32)
        for chunk in chunks:signal[:len(chunk)]+=chunk/2
        dest.write(signal)
for t in tracks:t.close()
print(sf.info(out))

