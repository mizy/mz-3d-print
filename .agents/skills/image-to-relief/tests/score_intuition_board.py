"""Score height-map samples against the separate Blender-rendered calibration board."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image

def score(prediction, truth):
    with np.load(prediction,allow_pickle=False) as d, np.load(truth,allow_pickle=False) as t:
        labels,reference=t['focus_labels'],t['detail_mm']
        report={}
        for key in ('coarse','height'):
            # Compare both on the board reference lattice; do not treat resampling as recovered detail.
            data=d[key]
            field=np.asarray(Image.fromarray(data).resize(reference.shape[::-1],Image.Resampling.BILINEAR))*.65
            means=[float(field[labels==k].mean()) for k in range(1,5)]
            targets=[float(reference[labels==k].mean()) for k in range(1,5)]
            report[key]={'grid_px':list(data.shape[::-1]),
                'relative_to_blank_training_mm':[x-means[0] for x in means],
                'target_relative_mm':[x-targets[0] for x in targets]}
        return {'scenes':['blank','paint','groove','painted_groove'],'results':report}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prediction',type=Path);p.add_argument('truth',type=Path)
    a=p.parse_args()
    print(json.dumps(score(a.prediction,a.truth),indent=2))
