"""Local product tests. PCT_AUDIO_TESTS=1 enables real MLX/Metal integration runs."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from .__main__ import edit
from .analysis import decide
from .models import ROOT, resolve
from .multitrack import consensus, validate
from .noise import WARNING, estimate, warning
from .render import plan


class ProductTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.out = self.base/"edit"
        self.threshold = json.loads((ROOT/"configs/noise.json").read_text())["threshold_db"]

    def wav(self, name, seconds, rate=16000, signal=None):
        p = self.base/(name+".wav")
        if signal is None:
            signal = np.zeros(round(seconds*rate), dtype=np.float32)
        sf.write(p, signal, rate)
        return p

    def test_bad_sync(self):
        a = self.wav("a", 1)
        b = self.wav("b", 1.5)
        self.assertEqual(validate([a,b])["frames"], 24000)
        with self.assertRaisesRegex(ValueError, "0,5"):
            edit([a, self.wav("long", 1.501)], self.out)
        with self.assertRaisesRegex(ValueError, "örnekleme"):
            edit([a, self.wav("rate", 1, 48000)], self.out)
        self.assertFalse(self.out.exists())

    def test_density(self):
        scores = np.array([[.6]*n + [.4]*(5-n) for n in range(6)])
        for density, minimum in [("temkinli",4), ("normal",3), ("cesur",2)]:
            data = [{} for _ in range(6)]
            decide(data, scores, [.5]*5, density)
            self.assertEqual([x["pred"] for x in data], [int(n>=minimum) for n in range(6)])

    def test_warning(self):
        noise = np.random.default_rng(42).normal(0,.03,16000).astype("f4")
        self.assertEqual(warning(estimate(noise), self.threshold), WARNING)
        self.assertIsNone(warning(estimate(np.zeros(16000)), self.threshold))
        self.assertIsNone(warning(self.threshold, self.threshold))

    def test_invalid_local_weights(self):
        with self.assertRaisesRegex(ValueError, "Yerel model"):
            resolve("asr", self.base)
        self.assertFalse(list(self.base.iterdir()))

    def test_two_mics_keep_veto_and_untranscribed_energy(self):
        folders = [self.base/"a", self.base/"b"]
        for i, p in enumerate(folders):
            p.mkdir()
            signal = np.zeros(16000, dtype="<f4")
            if i:
                signal[12000:12800] = .1
            signal.tofile(p/"mono.f32")
            (p/"energy.json").write_text('{"threshold": -45}')
        def token(a,b,cut):
            return dict(src_start_s=a,src_end_s=b,pred=int(cut),votes=5 if cut else 0,
                        score=float(cut),text="x",kind="word",cand_id=str(a))
        info = dict(rate=16000, frames=16000)
        tracks = [[token(0,1,True)], [token(.1,.3,True),token(.3,.6,False)]]
        combined = consensus(tracks,folders,info)
        _, kept = plan(combined,info,{"upper_s":.3,"target_s":.14})
        self.assertEqual(kept,[(4800,9600),(12000,12800)])

    @unittest.skipUnless(os.getenv("PCT_AUDIO_TESTS"), "Needs Apple silicon and local models")
    def test_real_silent_and_two_track_padding(self):
        a, b = self.wav("a",1), self.wav("b",1.3)
        result = edit(a, self.out)
        self.assertEqual(result["output_frames"],16000)
        self.assertIsNone(result["warning"])
        self.assertEqual(result["units"],0)
        self.assertTrue((self.out/"kesimler.csv").exists())
        result = edit([a,b], self.out, stems=True)
        for name in ("kanal_1.wav","kanal_2.wav","kurgu.wav"):
            self.assertEqual(sf.info(self.out/name).frames,20800)
            self.assertEqual(np.max(np.abs(sf.read(self.out/name)[0])),0)

    @unittest.skipUnless(os.getenv("PCT_AUDIO_TESTS"), "Needs Apple silicon and local models")
    def test_real_noisy_audio(self):
        signal, rate = sf.read(ROOT/"examples/tipik_ham.wav", frames=48000*8, dtype="float32")
        noise = np.random.default_rng(7).normal(0,np.sqrt(np.mean(signal**2)/10),signal.shape)
        src = self.wav("noisy",8,rate,signal+noise)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            edit(src,self.out,density="temkinli")
        report = json.loads((self.out/"calisma.json").read_text())
        self.assertEqual(report["warning"],WARNING)
        self.assertIn(WARNING,buf.getvalue())
        self.assertTrue(sf.info(self.out/"kurgu.wav").frames)
        self.assertEqual(report["minimum_votes"],4)


if __name__ == "__main__":
    unittest.main()
