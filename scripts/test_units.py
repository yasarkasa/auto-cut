"""Tests for the B2 interval rules and blind split. Run from repository root."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from build_units import Cuts, FRAME, TICKS, outcome, summary, voiced_gaps


class UnitTests(unittest.TestCase):
    def test_labels(self):
        cuts = Cuts([(10, 20), (23, 24)])
        self.assertEqual(outcome(0, 10, cuts), (0, False, False))
        self.assertEqual(outcome(0, 20, cuts), (1, False, False))
        self.assertEqual(outcome(0, 21, cuts), (None, True, False))
        self.assertEqual(outcome(18, 24, cuts), (1, False, False))
        self.assertEqual(outcome(18, 24, None), (None, None, None))

    def test_boundary(self):
        self.assertEqual(outcome(0, TICKS, Cuts([(0, 10*TICKS)])), (None, False, True))
        self.assertEqual(outcome(0, TICKS, Cuts([(0, 10*TICKS-1)])), (1, False, False))

    def test_gaps(self):
        x = np.zeros((100, 160), dtype="<f4")
        x[:15] = .1
        x[20:34] = .1
        x[45:90] = .1
        x[85:87] = 0
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"sample.f32"
            x.tofile(f)
            gaps, _ = voiced_gaps(f, [(60*FRAME, 62*FRAME, "word", "test")])
        self.assertEqual([(a//FRAME, b//FRAME) for a, b, _, _ in gaps],
                         [(0, 15), (45, 60), (62, 90)])

    def test_blind(self):
        r = dict(label=None, ambiguous=None, in_content_cut=None)
        self.assertEqual(summary("mecra4", [r]), {"episode":"mecra4", "units":1})
        with self.assertRaises(ValueError):
            summary("mecra4", [dict(r, label=0)])


if __name__ == "__main__":
    unittest.main()

