import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from benchmark_coin_marks import dilate_disk, masks, score


class CoinMarksTest(unittest.TestCase):
    def test_signed_marks_and_nearby_control(self):
        before=np.zeros((64,64),dtype=np.float32)
        after=before.copy()
        after[18:46,29:34]=-.01
        r=np.zeros_like(before)
        _,groove,control=masks(before,after,r,r)
        self.assertEqual(groove.sum(),140)
        self.assertTrue(control[30,25])
        self.assertFalse(control[30,28])
        self.assertFalse(control[1,1])
        self.assertEqual(score(before,after+.03,groove,control)["incision_more_negative_auc"],1)
        self.assertEqual(score(before,-after,groove,control)["incision_more_negative_auc"],0)
        self.assertEqual(score(before,before,groove,control)["incision_more_negative_auc"],.5)
        self.assertEqual(score(before,after,groove,control)["control_false_groove_fraction"],0)
        with self.assertRaises(ValueError):
            masks(before,-after,r,r)

    def test_dilate_disk_excludes_diagonal_and_never_wraps(self):
        mask=np.zeros((9,9),dtype=bool)
        mask[0,0]=True
        out=dilate_disk(mask,2)
        self.assertEqual(out.sum(),6)
        self.assertFalse(out[2,2])
        self.assertFalse(out[-1,0])


if __name__=="__main__":
    unittest.main()
