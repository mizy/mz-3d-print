"""Attribute polarity failure to cached native branches on fixed, scanned grooves."""
import argparse
import json
from pathlib import Path

import numpy as np

from benchmark_hannover_signed_profiles import FIXTURE
from benchmark_hannover_stl_stages import probes, sha


def compare(R, report_path):
    report={'scope':'Cached native model branch diagnosis at registered scan sections, no parameter fit, no change to model, no print-scale interpretation. Range across 13 offsets inside two pixels. Rows are not independent specimens.','groups':{}}
    for fx in json.loads(FIXTURE.read_text()):
     name=fx['group']; stem=fx['stem']
     sp=R/'hannover-signed-profiles-v1'/(stem+'-mm.npy')
     scan=np.load(sp,allow_pickle=False)
     file=R/'hannover-native-default-20261209'/(stem+'.npz')
     qs=[(y,x,~tag,np.eye(len(x))-d@np.linalg.pinv(d[tag])@np.eye(len(x))[tag])
         for y,x,tag,d,v in probes(fx,scan) if y>=2 and y<scan.shape[0]-2 and x.min()>=2 and x.max()<scan.shape[1]-2]
     offs=[(dy,dx) for dy in range(-2,3) for dx in range(-2,3) if dx*dx+dy*dy<=4]
     i=offs.index((0,0)); assert len(offs)==13
     with np.load(file,allow_pickle=False) as z:
      fields={k:z[k] for k in ('coarse','correction','height')}
     np.testing.assert_allclose(fields['coarse']+fields['correction'],fields['height'],atol=2e-7,rtol=1e-5)
     maps={}
     for k,a in fields.items():
      vals=np.array([[np.median((proj@a[y+dy,x+dx])[mid]) for y,x,mid,proj in qs] for dy,dx in offs])
      maps[k]=vals
     stats={}
     for k,v in maps.items():
      stats[k]={'zero_offset_negative':int((v[i]<-1e-9).sum()),'zero_offset_positive':int((v[i]>1e-9).sum()),
                'always_positive':int((v>1e-9).all(0).sum()),'always_negative':int((v< -1e-9).all(0).sum()),
                'max_negative_over_offsets':int((v< -1e-9).sum(1).max()),'zero_offset_median_model_height':float(np.median(v[i]))}
     report['groups'][name]={'profiles':len(qs),'prediction_sha256':sha(file),'scan_sha256':sha(sp),'coarse_positive_correction_negative':int(((maps['coarse'][i]>1e-9)&(maps['correction'][i]<-1e-9)).sum()),'coarse_negative_height_positive':int(((maps['coarse'][i]<-1e-9)&(maps['height'][i]>1e-9)).sum()),'branches':stats}
    report['fixtures_sha256']=sha(FIXTURE)
    report_path.write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache_root', type=Path)
    parser.add_argument('report_path', type=Path)
    args = parser.parse_args()
    compare(args.cache_root, args.report_path)


if __name__ == '__main__':
    main()
