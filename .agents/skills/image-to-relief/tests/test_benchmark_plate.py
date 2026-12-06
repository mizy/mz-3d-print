import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from benchmark_plate import evaluate
from relief import write_stl


class PlateReadbackTest(unittest.TestCase):
    def test_reads_actual_signed_groove_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            labels=np.zeros((64,64),np.int8)
            for k,(y,x) in enumerate(((15,15),(15,46),(46,15),(46,46)),1):
                labels[y-2:y+3,x-2:x+3]=k
            truth=np.where(labels>=3,-.22,0).astype(np.float32)
            np.savez(root/"truth.npz",detail_mm=truth,focus_labels=labels,board_width_mm=40.)
            q=write_stl(root/"plate.stl",1.82+truth[::-1],40.,40.)
            (root/"plate.json").write_text(json.dumps(q))
            r=evaluate(root/"plate.stl",root/"plate.json",root/"truth.npz",1.6)
            self.assertTrue(r["closed_single_solid"])
            self.assertTrue(r["groove_below_minus_0_03_mm"])
            self.assertTrue(r["paint_abs_below_0_02_mm"])
            self.assertAlmostEqual(r["signed_profiles_mm"]["groove"]["stl"],-.22,places=5)
            q["sha256"]="0"*64
            (root/"plate.json").write_text(json.dumps(q))
            with self.assertRaisesRegex(ValueError,"differs"):
                evaluate(root/"plate.stl",root/"plate.json",root/"truth.npz",1.6)


if __name__=="__main__":
    unittest.main()
