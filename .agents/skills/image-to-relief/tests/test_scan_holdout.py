import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from scan_holdout import light_image, orient


class ScanProjectionTest(unittest.TestCase):
    def test_each_facing_is_right_handed(self):
        for k in ("+x", "-x", "+y", "-y", "+z", "-z"):
            with self.subTest(k=k):
                mat=orient(np.eye(3),k)
                self.assertAlmostEqual(np.linalg.det(mat),1)
                self.assertEqual(mat["xyz".index(k[1]),2], 1 if k[0]=="+" else -1)

    def test_opposed_lighting_changing_brightness_not_geometry(self):
        z=np.tile(np.linspace(0,1,32),(32,1))
        hit=np.ones_like(z,dtype=bool)
        a=light_image(z,hit,0,20)
        b=light_image(z,hit,np.pi,20)
        self.assertEqual(a.shape,(32,32,3))
        self.assertGreater(float(b.mean()),float(a.mean()))
        self.assertTrue(np.allclose(z[0],np.linspace(0,1,32)))


if __name__ == "__main__":
    unittest.main()
