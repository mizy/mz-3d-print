import sys,unittest
from pathlib import Path
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from train_frequency_pairs import paired_loss

class FrequencyPairsTest(unittest.TestCase):
    def test_only_compares_matched_pairs(self):
        z=torch.rand(3,8,17,13)
        logits=z.repeat_interleave(2,dim=0)
        self.assertEqual(float(paired_loss(logits)),0.)
        logits[1,0] += 4
        self.assertGreater(float(paired_loss(logits)),0.)
        with_extra=torch.cat((torch.rand(3,8,17,13),logits))
        torch.testing.assert_close(paired_loss(with_extra),paired_loss(logits))
