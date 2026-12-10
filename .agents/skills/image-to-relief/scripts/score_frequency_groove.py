"""Read a frozen frequency prediction against the preregistered measured groove."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from benchmark_hannover_signed_profiles import FIXTURE, compare


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset',type=Path);p.add_argument('prediction',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    contract=next(v for v in json.loads(FIXTURE.read_text()) if v['group']=='JC-Rillen')
    root=a.dataset/contract['stem']
    scan,rgb=[np.load(str(root)+s,allow_pickle=False) for s in ('-mm.npy','-rgb.npy')]
    with np.load(a.prediction,allow_pickle=False) as f:
        bands=f['band']
        if abs(bands.shape[0]/bands.shape[1] - scan.shape[0]/scan.shape[1])>.005:
            p.error('Prediction is not in the registered camera aspect ratio')
        if str(f['architecture'])!='frequency-to-eight-height-v1':
            p.error('Expected the frozen frequency model')
        expected=np.einsum('c,chw->hw',np.arange(8),f['band_probability'])
    data={}
    for k,array,resample in [('printed_band',bands,Image.Resampling.NEAREST),
                             ('soft_expected_band',expected,Image.Resampling.BILINEAR)]:
        pred=np.asarray(Image.fromarray(np.float32(array)).resize(scan.shape[::-1],resample))
        r=compare(contract,scan,pred,rgb)
        data[k]={'scored_profiles':r['scored_profiles'],
                 'correct_negative_core_count':r['readouts']['disparity']['correct_negative_core_count'],
                 'within_profile_auc':r['readouts']['disparity']['mean_within_profile_auc']}
    with a.output.open('x') as f:
        json.dump({'specimen':contract['group'],'relative_bands_not_mm':True,'results':data},f,indent=2)


if __name__=='__main__':
    main()
