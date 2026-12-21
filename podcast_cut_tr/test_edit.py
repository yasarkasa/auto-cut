"""Run with .venv/bin/python -m unittest podcast_cut_tr.test_edit"""
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
from .render import render,plan
from .recut import ROOT,decode
from .infer import frozen

class EditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.source=self.base/"girdi ses.wav"
        self.out=self.base/"kurgu.wav"
        self.info={"frames":48000,"rate":16000}
        self.pause=json.loads((ROOT/"configs/pause.json").read_text())
    def unit(self,x,y,cut=False,kind="word"):
        return dict(kind=kind,src_start_s=x,src_end_s=y,pred=cut,cand_id=str(x),text="şey",score=.8,votes=4)
    def test_v1(self):
        self.assertEqual(frozen()["main"],"early")
    def test_short_and_long(self):
        upper=self.pause["upper_s"]
        units=[self.unit(0,.5),self.unit(.5+upper,1),self.unit(2,3)]
        edits,kept=plan(units,self.info,self.pause)
        self.assertEqual([r["reason"] for r in edits],["pause"])
        self.assertAlmostEqual(sum(b-a for a,b in kept)/16000-.01,2+self.pause["target_s"])
    def test_voiced_island(self):
        units=[self.unit(0,1),self.unit(1.15,1.85,False,"voiced_gap"),self.unit(2,3)]
        self.assertEqual(plan(units,self.info,self.pause)[0],[])
    def test_removed_middle(self):
        units=[self.unit(0,.8),self.unit(1.25,1.5,True),self.unit(2,3)]
        edits,kept=plan(units,self.info,self.pause)
        self.assertEqual(len(kept),2)
        self.assertEqual([r["reason"] for r in edits],["pause","early_word","pause"])
        self.assertAlmostEqual(sum(b-a for a,b in kept)/16000-.01,1.8+self.pause["target_s"])
    def test_join_and_edges(self):
        units=[self.unit(0,.2,True),self.unit(.7,.9,True),self.unit(.9,1,True),self.unit(2,3,True)]
        _,kept=plan(units,self.info,self.pause)
        self.assertEqual(kept,[(3200,11200),(16000,32000)])
        signal=np.r_[np.full(16000,.5),np.full(32000,-.5)]
        sf.write(self.source,signal,16000)
        t,n=render(self.source,self.out,kept,16000)
        self.assertEqual(n,23840)
        self.assertEqual(t[1]["crossfade_frames"],160)
        y,sr=sf.read(self.out)
        self.assertEqual(sr,16000)
        self.assertLess(np.max(np.abs(np.diff(y))),.007)
    def test_mixed_decode(self):
        sf.write(self.source,np.tile([.625,-.125],(44100,1)),44100)
        f=self.base/"a.f32"
        decode(self.source,f)
        y=np.fromfile(f,dtype=np.float32)
        self.assertEqual(len(y),16000)
        self.assertTrue(np.allclose(y[300:-300],.25,atol=.00001))
    def test_very_short_fragments(self):
        sf.write(self.source,np.zeros(500),16000)
        t,n=render(self.source,self.out,[(0,12),(256,260),(400,500)],16000)
        self.assertEqual(n,112)
        self.assertEqual([c["crossfade_frames"] for c in t],[0,2,2])
    def test_no_recognized_words(self):
        edits,kept=plan([],self.info,self.pause)
        self.assertEqual(edits,[])
        self.assertEqual(kept,[(0,48000)])
if __name__=="__main__":unittest.main()
