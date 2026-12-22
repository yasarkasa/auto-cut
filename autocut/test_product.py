"""Local product tests. PCT_AUDIO_TESTS=1 enables real MLX/Metal integration runs."""
import contextlib
import io
import json
import os
import subprocess
import sys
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
from .protect import protect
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
        with self.assertRaisesRegex(ValueError, r"0\.5"):
            edit([a, self.wav("long", 1.501)], self.out)
        with self.assertRaisesRegex(ValueError, "sample rate"):
            edit([a, self.wav("rate", 1, 48000)], self.out)
        self.assertFalse(self.out.exists())

    def test_density(self):
        scores = np.array([[.6]*n + [.4]*(5-n) for n in range(6)])
        for density, minimum in [("conservative",4), ("normal",3), ("aggressive",2)]:
            data = [{} for _ in range(6)]
            decide(data, scores, [.5]*5, density)
            self.assertEqual([x["pred"] for x in data], [int(n>=minimum) for n in range(6)])

    def test_warning(self):
        noise = np.random.default_rng(42).normal(0,.03,16000).astype("f4")
        self.assertEqual(warning(estimate(noise), self.threshold), WARNING)
        self.assertIsNone(warning(estimate(np.zeros(16000)), self.threshold))
        self.assertIsNone(warning(self.threshold, self.threshold))

    def test_invalid_local_weights(self):
        with self.assertRaisesRegex(ValueError, "The local model"):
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

    def test_speech_protection_preserves_original_votes_and_vetoes_other_track(self):
        voiced = np.zeros(300, dtype=bool)
        voiced[20:29] = True
        voiced[32:39] = True
        word = dict(src_start_s=0., src_end_s=1., pred=1, kind="word",
                    votes=5, score=.9, cand_id="word", text="test")
        gap = dict(word, kind="voiced_gap", src_start_s=1., src_end_s=2.05)
        protected, seconds = protect([word, gap], voiced)
        self.assertEqual([part["pred"] for part in protected], [1, 0, 1, 0])
        self.assertAlmostEqual(seconds, 1.30)
        self.assertEqual((word["pred"], gap["pred"]), (1, 1))

        other = dict(word, src_start_s=.10, src_end_s=.70)
        folders = [self.base/"first", self.base/"second"]
        for folder in folders:
            folder.mkdir()
            np.zeros(48000, dtype="<f4").tofile(folder/"mono.f32")
            (folder/"energy.json").write_text('{"threshold": -45}')
        info = dict(rate=16000, frames=48000)
        combined = consensus([protected, [other]], folders, info)
        edits, _ = plan(combined, info, {"upper_s": .3, "target_s": .14})
        self.assertFalse(any(row["start_s"] < .42 and row["end_s"] > .17 for row in edits))

    @unittest.skipUnless(os.getenv("PCT_AUDIO_TESTS"), "Needs Apple silicon and local models")
    def test_cli_audit_records_original_decisions(self):
        signal, rate = sf.read(ROOT/"examples/tipik_ham.wav", frames=48000*8, dtype="float32")
        source = self.wav("sample", 8, rate, signal)
        audit = self.base/"audit"
        subprocess.run([sys.executable, "-B", "-m", "autocut", "edit", str(source),
                        "--out", str(self.out), "--audit", str(audit)],
                       cwd=ROOT, check=True, capture_output=True, text=True)
        decisions = [json.loads(line) for line in (audit/"decisions.jsonl").read_text().splitlines()]
        self.assertTrue(decisions)
        self.assertTrue(all(unit["pred"] == (unit["votes"] >= 3) for unit in decisions))
        self.assertTrue((audit/"timeline.json").is_file())
        receipt = json.loads((self.out/"run.json").read_text())["speech_protection"]
        self.assertTrue(receipt["enabled"])
        self.assertEqual(receipt["protected_seconds"], sum(receipt["protected_seconds_by_track"]))

    @unittest.skipUnless(os.getenv("PCT_AUDIO_TESTS"), "Needs Apple silicon and local models")
    def test_real_silent_and_two_track_padding(self):
        a, b = self.wav("a",1), self.wav("b",1.3)
        result = edit(a, self.out)
        self.assertEqual(result["output_frames"],16000)
        self.assertIsNone(result["warning"])
        self.assertEqual(result["units"],0)
        self.assertTrue((self.out/"cuts.csv").exists())
        result = edit([a,b], self.out, stems=True)
        for name in ("edited_1.wav","edited_2.wav","edited.wav"):
            self.assertEqual(sf.info(self.out/name).frames,20800)
            self.assertEqual(np.max(np.abs(sf.read(self.out/name)[0])),0)

    @unittest.skipUnless(os.getenv("PCT_AUDIO_TESTS"), "Needs Apple silicon and local models")
    def test_real_noisy_audio(self):
        signal, rate = sf.read(ROOT/"examples/tipik_ham.wav", frames=48000*8, dtype="float32")
        noise = np.random.default_rng(7).normal(0,np.sqrt(np.mean(signal**2)/10),signal.shape)
        src = self.wav("noisy",8,rate,signal+noise)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            edit(src,self.out,density="conservative")
        report = json.loads((self.out/"run.json").read_text())
        self.assertEqual(report["warning"],WARNING)
        self.assertIn(WARNING,buf.getvalue())
        self.assertTrue(sf.info(self.out/"edited.wav").frames)
        self.assertEqual(report["minimum_votes"],4)


if __name__ == "__main__":
    unittest.main()
