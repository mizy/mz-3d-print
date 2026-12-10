import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from export_height_layers import compose
from relief import write_stl, STL


class ExportHeightLayersTest(unittest.TestCase):
    def test_nested_masks_to_eight_stl_elevations(self):
        labels=np.tile(np.arange(8),(6,1))
        masks=labels[None]>=np.arange(8)[:,None,None]
        samples,counts=compose(masks,1.6,1.4)
        self.assertEqual(counts.tolist(),[6]*8)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'eight.stl'
            report=write_stl(path,samples,80,60)
            self.assertTrue(report['closed_oriented_mesh'])
            records=np.fromfile(path,dtype=STL,offset=84)
            np.testing.assert_allclose(np.unique(records['vertex'][:,:,2]),
                [0,*np.linspace(1.6,3,8)],atol=2e-7)

    def test_rejects_floating_island(self):
        masks=np.ones((8,3,3),dtype=bool)
        masks[2,1,1]=False
        with self.assertRaises(ValueError):
            compose(masks,1.6,1.4)


if __name__=='__main__':
    unittest.main()
