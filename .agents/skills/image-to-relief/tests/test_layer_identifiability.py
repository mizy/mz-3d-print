import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from benchmark_layer_halo import cases
from benchmark_layer_identifiability import ambiguous_groups, fixed_light_rows, score

class LayerIdentifiabilityTest(unittest.TestCase):
    def test_mirrored_unsigned_is_separate_from_fixed_light(self):
        self.assertEqual(ambiguous_groups((x,z) for _,_,_,x,z,*_ in cases()),6)
        rows=list(fixed_light_rows())
        self.assertEqual(ambiguous_groups((x,z) for _,_,_,x,z,_ in rows),0)
        truth=np.stack([np.rint(3+10*r[4]).astype(int) for r in rows])
        q=score(rows,truth)
        self.assertEqual(q['signed_pass_counts'],{'ridge':6,'groove':6})
        self.assertEqual(q['halo_changed_core_fraction'],0.)
