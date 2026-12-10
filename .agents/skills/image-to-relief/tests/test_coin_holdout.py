"""Check scan projection and texture are sampled from the same visible triangle."""
import struct
import unittest

import numpy as np
from coin_holdout import mesh_triangles, raster


def chunk(tag, payload):
    return struct.pack("<HI", tag, 6+len(payload))+payload


class CoinProjectionTest(unittest.TestCase):
    def test_fixture_3ds_indices_and_bounds(self):
        xyz = [[-1, 1, 0], [3, 0, 2], [0, 3, 3]]
        uv = [[0, 0], [1, 0], [0, 1]]
        face = chunk(0x4120, struct.pack("<5H", 1, 2, 0, 1, 0))
        verts = chunk(0x4110, struct.pack("<H", 3)+np.asarray(xyz, dtype="<f4").tobytes())
        coords = chunk(0x4140, struct.pack("<H", 3)+np.asarray(uv, dtype="<f4").tobytes())
        data = chunk(0x4D4D, chunk(0x3D3D, chunk(0x4000, b"coin\0"+chunk(0x4100, face+verts+coords))))
        v, t = mesh_triangles(data)
        np.testing.assert_equal(v[0], np.asarray(xyz)[[2, 0, 1]])
        np.testing.assert_equal(t[0], np.asarray(uv)[[2, 0, 1]])
        with self.assertRaisesRegex(ValueError, "chunk exceeds parent"):
            mesh_triangles(data[:-1])

    def test_nearest_triangle_owns_depth_and_uv(self):
        a = np.array([[-2, -2, 1], [4, 0, 1], [0, 4, 1]], float)
        b = np.array([[0, 0, 2], [3, 0, 5], [0, 3, 2]], float)
        ta = np.zeros((3, 2))
        tb = np.array([[0, 0], [1, 0], [0, 1]], float)
        z, uv = raster(np.stack((a, b)), np.stack((ta, tb)), 6)
        self.assertEqual(z[1, 1], 3)
        np.testing.assert_allclose(uv[1, 1], [1/3, 1/3])
        self.assertEqual(z[0, 4], 1)
        self.assertEqual(z[5, 5], -np.inf)
        zz, tt = raster(np.stack((b, a)), np.stack((tb, ta)), 6)
        np.testing.assert_array_equal(z, zz)
        np.testing.assert_array_equal(uv, tt)


if __name__ == "__main__":
    unittest.main()
