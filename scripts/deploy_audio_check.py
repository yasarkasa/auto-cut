"""Compare actual PCM samples against source at every splice and each retained clip."""
from deploy_score import JOBS,R,ROOT,sf,np,json,read,csv_out

def qa(ep):
    source=JOBS[ep]
    kept=json.loads((R/f"private/{ep}/timeline.json").read_text())
    decisions=read(R/f"{ep}/kesimler.csv")
    with sf.SoundFile(source) as raw,sf.SoundFile(R/f"{ep}/kurgu.wav") as output:
        rate=raw.samplerate
        assert output.samplerate==rate and output.channels==1
        def block(f,first,n):
            f.seek(first)
            return f.read(n,dtype="float32",always_2d=True).mean(1)
        def source_range(c):
            return round(c["src_start_s"]*rate),round(c["src_end_s"]*rate)
        def out_range(c):
            return round(c["timeline_start_s"]*rate),round(c["timeline_end_s"]*rate)
        errors=[];short=0
        for j,c in enumerate(kept):
            a,b=source_range(c);l,h=out_range(c)
            assert h-l==b-a
            n=c["crossfade_frames"]
            if j:
                u,v=source_range(kept[j-1])
                assert n==min(round(.01*rate),(v-u)//2,(b-a)//2)
                assert l==out_range(kept[j-1])[1]-n
                short+=int(n<round(.01*rate))
                if n:
                    ramp=np.linspace(0,1,n,dtype="float32") if n>1 else np.array([.5])
                    expected=block(raw,v-n,n)*(1-ramp)+block(raw,a,n)*ramp
                    errors.append(np.max(np.abs(block(output,l,n)-expected)))
            nextfade=kept[j+1]["crossfade_frames"] if j+1<len(kept) else 0
            if h-nextfade>l+n:
                k=(h-l-nextfade+n)//2
                errors.append(abs(block(output,l+k,1)[0]-block(raw,a+k,1)[0]))
        assert max(errors)<2**-21, max(errors)
        return dict(episode=ep,rate=rate,channels=output.channels,frames=output.frames,
                    events=len(decisions),joins=len(kept)-1,short_joins=short,max_sample_error=float(max(errors)))
if __name__=="__main__":
    records=[qa(ep) for ep in JOBS]
    csv_out(R/"audio_validation.csv",records)
    print(*records,sep="\n")
