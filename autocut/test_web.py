"""Web session tests with a stand-in editor. No models or macOS tools are needed."""
import contextlib
import http.client
import io
import json
import threading
import time
import unittest
from collections import namedtuple
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import numpy as np
import soundfile as sf

from . import control, models, web
from .models import DownloadError
from .render import plan

Usage = namedtuple("Usage", "total used free")


class WebTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.server = web.ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
        self.server.session = web.Session(Path(folder.name), lambda *a, **k: self.editor(*a, **k), None)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        quiet = contextlib.redirect_stderr(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def editor(self, paths, out, **options):
        self.options, self.names = options, [p.name for p in paths]
        out.mkdir(exist_ok=True)
        sf.write(out/"edited.wav", np.ones(1600)*.1, 16000)
        return dict(source=dict(seconds=1), output_seconds=.1, warning=None, files=["edited.wav"],
                    early_cuts=1, pause_cuts=0, speech_protection=dict(protected_seconds=.7))

    def request(self, method, path, body=None):
        link = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        link.request(method, self.server.session.prefix+path, body, {"X-Auto-Cut": "1"})
        answer = link.getresponse()
        data = answer.read()
        link.close()
        return answer.status, json.loads(data) if "json" in answer.getheader("Content-Type", "") else data

    def begin(self, name="input0.wav", **options):
        key = self.request("POST", "new", '{"need": 10}')[1]["key"]
        self.assertEqual(self.request("POST", f"{key}/{name}", b"audio")[0], 200)
        body = json.dumps(dict(density="normal", count=1, **options))
        self.assertEqual(self.request("POST", f"{key}/edit", body)[0], 200)
        return key

    def finish(self, key):
        for _ in range(200):
            job = self.request("GET", f"{key}/status")[1]
            if job["stage"] in ("done", "error", "cancelled"):
                return job
            time.sleep(.02)
        self.fail("The edit did not finish.")

    def test_options_formats_and_cleanup(self):
        key = self.begin("input0.m4a", protect=False, trim=True)
        job = self.finish(key)
        self.assertEqual((job["stage"], job["protected"]), ("done", .7))
        self.assertEqual(self.names, ["input0.m4a"])
        self.assertEqual((self.options["speech_protection"], self.options["trim_ends"]), (False, True))
        self.finish(self.begin())
        self.assertEqual((self.options["speech_protection"], self.options["trim_ends"]), (True, False))
        self.assertFalse((self.server.session.root/key).exists())
        key = self.request("POST", "new", '{"need": 10}')[1]["key"]
        self.assertEqual(self.request("POST", f"{key}/input0.txt", b"x")[0], 400)

    def test_error_messages(self):
        for error, text in [(DownloadError("Check your internet connection."), "Check your internet connection."),
                            (ValueError("Empty or invalid WAV file."), "Empty or invalid WAV file."),
                            (OSError(28, "No space left on device"), web.FULL),
                            (RuntimeError("xlsr worker failed"), "Editing failed. See the log for details.")]:
            def fail(*args, error=error, **options):
                raise error
            self.editor = fail
            self.assertEqual(self.finish(self.begin()), dict(stage="error", message=text, note=None))

    def test_missing_sample(self):
        self.assertEqual(self.request("GET", "sample")[0], 200)
        with mock.patch.object(web, "ROOT", Path("missing")):
            self.assertEqual(self.request("GET", "sample")[0], 404)

    def test_full_disk(self):
        with mock.patch.object(web.shutil, "disk_usage", return_value=Usage(1, 1, 0)):
            self.assertEqual(self.request("POST", "new", '{"need": 10}'), (507, {"message": web.FULL}))
            self.assertEqual(web.explain(RuntimeError("System error."), "."), web.FULL)
        self.assertEqual(self.request("POST", "new", "")[0], 400)

    def test_cancel_and_edit_again(self):
        def slow(paths, out, progress, **options):
            while True:
                progress("asr", 1, 1)
                time.sleep(.01)
        normal, self.editor = self.editor, slow
        key = self.begin()
        self.assertEqual(self.request("POST", f"{key}/cancel", "")[0], 200)
        self.assertEqual(self.finish(key)["stage"], "cancelled")
        self.editor = normal
        self.assertEqual(self.finish(self.begin())["stage"], "done")

    def test_edits_wait_for_each_other(self):
        with TemporaryDirectory() as folder, mock.patch.object(models, "NUMBA", Path(folder)):
            with models.one_edit():
                threading.Timer(.7, control.stopping.set).start()
                with self.assertRaises(control.Cancelled), models.one_edit():
                    self.fail("Two edits ran at the same time.")
                self.assertEqual(control.note, "Waiting for another edit to finish")
            control.reset()
            with models.one_edit():
                self.assertIsNone(control.note)

    def test_end_silence(self):
        def unit(a, b, cut=0):
            return dict(kind="word", src_start_s=a, src_end_s=b, pred=cut, cand_id="x", text="x", score=.8, votes=4)
        units = [unit(1, 1.5, 1), unit(3, 4), unit(4.1, 5), unit(8, 8.5, 1)]
        info, pause = dict(rate=1000, frames=10000), dict(upper_s=.3, target_s=.14)
        self.assertEqual(plan(units, info, pause)[1], [(0, 1000), (1500, 8000), (8500, 10000)])
        edits, kept = plan(units, info, pause, True)
        self.assertEqual(kept, [(2500, 5500)])
        self.assertEqual(sum(e["end_frame"]-e["start_frame"] for e in edits), 7000)
        self.assertEqual(plan([unit(1, 2, 1)], info, pause, True)[1], [(0, 1000), (2000, 10000)])
        self.assertEqual(plan([unit(.2, 9.8)], info, pause, True)[1], [(0, 10000)])

    def tearDown(self):
        control.reset()


if __name__ == "__main__":
    unittest.main()
