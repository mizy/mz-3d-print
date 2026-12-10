import sys
import unittest
from pathlib import Path

import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from benchmark_layer_halo import analyze, cases, decode


class HaloBenchmarkTest(unittest.TestCase):
    def test_one_change_pairs_and_known_signs(self):
        rows=list(cases())
        self.assertEqual(len(rows),24)
        np.testing.assert_array_equal(rows[0][3],rows[1][3])  # Azimuth does not change a flat plane.
        np.testing.assert_array_equal(rows[0][4],rows[2][4])  # Halo has identical geometry.
        self.assertGreater(float(np.abs(rows[0][3]-rows[2][3]).max()),.2)
        np.testing.assert_array_equal(rows[4][4],rows[5][4])  # Real ridge, unchanged geometry.
        self.assertGreater(float(np.abs(rows[4][3]-rows[5][3]).max()),.05)
        truth=np.stack([np.clip(np.rint(3+r[4]*10),0,7).astype(int) for r in rows])
        r=analyze(rows,truth)
        self.assertTrue(all(q['correct'] for q in r['ridge']+r['groove']))
        self.assertTrue(all(q['ring_changed_fraction']==0 for q in r['halo']))
        self.assertTrue(all(q['band_mae']==0 for q in r['same_geometry_drift']))
        with_halo=truth.copy()
        with_halo[2,rows[2][5]]=5
        self.assertEqual(analyze(rows,with_halo)['halo'][0]['ring_changed_fraction'],1.)

    def test_mode_and_lower_median_can_differ(self):
        p=torch.tensor([.20,.19,.18,.17,.15,.09,.01,.01]).reshape(1,8,1,1)
        r=decode(p)
        self.assertEqual(r['mode'].item(),0)
        self.assertEqual(r['median'].item(),2)
        p[:, :, 0, 0]=torch.tensor([0.,.5,0.,.5,0.,0.,0.,0.])
        self.assertEqual(decode(p)['median'].item(),1)


if __name__=='__main__':
    unittest.main()
