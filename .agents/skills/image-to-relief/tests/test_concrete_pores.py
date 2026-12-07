from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_concrete_oracle import scan_normals
from benchmark_concrete_pores import compare, integrate, regions, summarize_specimens


class ConcretePoresTest(unittest.TestCase):
    def test_scan_oracle_sign_with_invalid_edge(self):
        y, x = np.indices((120, 220))
        z = 100 - 15 * np.exp(-((x-110)/24)**2-((y-60)/17)**2)
        z[:5] = np.nan
        normal = scan_normals(z)
        np.testing.assert_allclose(np.linalg.norm(normal, axis=-1), 1.)
        h = integrate(normal)
        self.assertLess(h[60, 110], h[60, 175])
        normal[..., :2] *= -1
        np.testing.assert_allclose(integrate(normal), -h)
        with self.assertRaisesRegex(ValueError, "No valid"):
            scan_normals(np.zeros((10, 10)))

    def test_rectangular_signed_integration(self):
        y, x = np.indices((120, 240))
        r = ((x - 121) / 24.)**2 + ((y - 58) / 16.)**2
        base = -4. * np.exp(-r)
        gy, gx = np.gradient(base)
        normal = np.stack((-gx, gy, np.ones_like(gx)), axis=-1)
        shape = integrate(normal)
        dx = shape[58, 121] - shape[58, 193]
        dy = shape[58, 121] - shape[104, 121]
        self.assertAlmostEqual(dx, -4., delta=.06)
        self.assertAlmostEqual(dy, -4., delta=.06)
        flat = np.broadcast_to([0., 0., 1.], normal.shape)
        np.testing.assert_array_equal(integrate(flat), 0.)

    def test_true_and_appearance_regions(self):
        y, x = np.indices((180, 250))
        labels = np.zeros_like(x, dtype=np.uint8)
        labels[(x-63)**2+(y-80)**2 < 20**2] = 255
        labels[(x-158)**2+(y-80)**2 < 20**2] = 128
        height = 250 + x * .2 + y * .08
        height[labels == 255] -= 25
        luma = 200. - 70 * (labels > 0)
        rows = [regions(labels, height, luma, height, c)[0] for c in (255,128)]
        self.assertAlmostEqual(rows[0]["ref_counts"], -25)
        self.assertAlmostEqual(rows[1]["ref_counts"], 0)
        self.assertEqual(rows[0]["luma"], rows[1]["luma"])

    def test_pair_controls_and_rank(self):
        def pore(h, p, width=10):
            return dict(ref_counts=h, pred_px=p, radius_px=width, ring_rms_counts=2., luma=-20.)
        pores = [pore(-30, -3), pore(-20, -2), pore(-10, -1), pore(-40, -4, width=17)]
        ref = compare(pores, [pore(0, -10)])
        self.assertEqual(ref["paired"]["1.25"]["pairs"], 3)
        scores = ref["paired"]["1.25"]["scores"]
        self.assertEqual(scores["model"], dict(correct=3, reversed=0, tied=0))
        self.assertEqual(scores["fixed"], dict(correct=0, reversed=0, tied=3))
        self.assertEqual(ref["signed_depth_rank"], 1.)
        self.assertEqual(ref["decoys_deeper_than_median_pore"], 1)
        for r in pores:
            r["pred_px"] *= -1
        self.assertEqual(compare(pores, [])["paired"]["1.25"]["scores"]["model"]["reversed"], 3)


    def test_signed_appearance_does_not_depend_on_pore_reference(self):
        common = dict(xyxy=[0, 0, 10, 10], radius_px=10., ring_rms_counts=2., luma=-30.)
        controls = [dict(common, ref_counts=0., pred_px=h) for h in (-1., .1, .5, 0.)]
        pore = dict(common, ref_counts=-20., pred_px=1.)
        scored = compare([pore], controls, signed_decoys=True)
        self.assertEqual(scored["decoys_deeper_than_median_pore"], 4)
        signed = scored["appearance_signed"]
        self.assertEqual(signed["predicted_negative"], 1)
        self.assertEqual(signed["relative_pore_median_px"], 1.)
        self.assertEqual([r["predicted_height_px"] for r in signed["controls"]],
                         [-1., .1, .5, 0.])
        no_pores = compare([], controls, signed_decoys=True)
        self.assertIsNone(no_pores["decoys_deeper_than_median_pore"])
        self.assertEqual(no_pores["appearance_signed"]["predicted_negative"], 1)

    def test_capture_grouping_preserves_same_field_pair_counts(self):
        def pore(h, p, luma):
            return dict(ref_counts=h, pred_px=p, radius_px=10., ring_rms_counts=1., luma=luma)
        model = compare([pore(-15, -5., -3.), pore(-4, -1., -7.)], [], paired_overlap=True)
        dark = compare([pore(-15, -1., -7.), pore(-4, -5., -3.)], [], paired_overlap=True)
        empty = compare([pore(-8, -5., -3.)], [], paired_overlap=True)
        results = {"A": model, "B": dark, "C": empty}
        manifest = {k: {"specimen": "M3"} for k in results}
        report = summarize_specimens(manifest, results)
        self.assertEqual(report["M3"]["captures"], ["A", "B", "C"])
        self.assertEqual(report["M3"]["paired"]["1.25"],
                         dict(pairs=2, overlap=dict(both=0, model_only=1, darkness_only=1,
                                                  neither=0)))


if __name__ == "__main__":
    unittest.main()
