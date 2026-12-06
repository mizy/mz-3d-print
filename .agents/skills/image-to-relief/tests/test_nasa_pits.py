"""Unit checks; no external downloads or model weights."""
import unittest
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from benchmark_nasa_pits import profile_stats
from prepare_nasa_pits import mask_metrics


class NasaPits(unittest.TestCase):
    def test_depth_masks_distinguish_equal_color_pit_and_flat(self):
        z = np.zeros((96, 96))
        z[40:46, 40:46] = -.05
        z[6:12, 6:12] = -.05  # tile edge, not evaluable
        z[30, 30] = np.nan
        rgb = np.full((*z.shape, 3), 160, dtype='uint8')
        rgb[40:46, 40:46] = 64
        rgb[51:58, 41:48] = 64  # same color, no negative height
        pits, flat, dark = mask_metrics(z, rgb, np.ones(z.shape, bool))
        self.assertEqual((pits > 0).sum(), 36)
        self.assertTrue(dark[55, 45])
        self.assertTrue(flat[55, 45])
        self.assertFalse(flat[30, 30])
        self.assertFalse(dark[43, 43])
        result = profile_stats(z + 1., z, pits, flat, dark)
        np.testing.assert_allclose(result['profiles_mm'], [[-.05, -.05]])
        self.assertEqual(result['dark_false_negative'], 0)
        false_prediction = z.copy()
        false_prediction[dark] = -.09
        self.assertGreater(profile_stats(false_prediction, z, pits, flat, dark)['dark_false_negative'], 0)

    def test_rejects_misaligned_fields(self):
        z = np.zeros((4, 4))
        with self.assertRaisesRegex(ValueError, 'same sampling grid'):
            profile_stats(z.T[:-1], z, z, z, z)


if __name__ == '__main__':
    unittest.main()
