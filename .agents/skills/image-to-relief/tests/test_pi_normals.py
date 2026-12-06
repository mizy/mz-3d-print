import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from benchmark_pi_normals import paired_score, score
from prepare_pi_normals import opposite_pairs


class PiNormalTest(unittest.TestCase):
    def test_positive_reversed_and_flat_slopes(self):
        yy,xx=np.mgrid[:18,:20].astype(np.float32)
        z=.2*xx+.1*yy
        n=np.empty((*z.shape,3),np.float32); n[:]=[-.2,.1,1.]
        n/=np.linalg.norm(n,axis=-1,keepdims=True)
        valid=np.ones(z.shape,bool)
        self.assertEqual(score(z,n,valid)["signed_gradient_agreement"],1)
        self.assertEqual(score(-z,n,valid)["signed_gradient_agreement"],0)
        self.assertEqual(score(z*0,n,valid)["active_predicted_slope_fraction"],0)
        self.assertEqual(paired_score(z,z,n,valid)["both_correct"],1)
        self.assertEqual(paired_score(z,-z,n,valid)["one_correct"],1)
        self.assertEqual(paired_score(-z,z*0,n,valid)["neither_correct"],1)

    def test_light_pair_mirrors_azimuth_not_z(self):
        directions=np.array([[0,.6,.8],[0,-.6,.8],[0,-.6,-.8],[0,-.47,.88]])
        pairs=opposite_pairs(directions,["a","mirror","negated","near"],anchors=("a",))
        self.assertEqual(pairs[0]["opposite"],"mirror")
        self.assertAlmostEqual(pairs[0]["angle_to_mirrored_deg"],0)
        with self.assertRaises(ValueError):
            opposite_pairs(directions[[0,2]],["a","negated"],anchors=("a",))


if __name__=="__main__":
    unittest.main()
