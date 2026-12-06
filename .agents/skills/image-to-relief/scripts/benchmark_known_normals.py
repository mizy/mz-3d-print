"""Use measured NASA height to test normal integration, never RGB prediction."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_erosion, distance_transform_edt

from benchmark_nasa_pits import profile_stats
from normal_detail import fit_normal_relief, normal_detail
from relief import sha

def oracle_integration(field, width, lowpass, clamp=True, highpass=True):
    ny,nx=field.shape[:2]
    x,y,z,confidence=field.transpose(2,0,1)
    keep=(np.abs(z)>.38) if clamp else np.ones_like(z,dtype=bool)
    keep &= confidence>.5
    den=np.where(keep,z,1.0)
    taper=lambda n: np.minimum(1,np.minimum(np.arange(n),np.arange(n)[::-1])/max(2,n*.08))
    taper=taper(ny)[:,None]*taper(nx)[None,:]
    slope=lambda a: np.where(keep,np.clip(a/den,-1.5,1.5) if clamp else a/den,0)*taper
    fx=np.fft.rfftfreq(nx,width/(nx-1))[None,:]
    fy=np.fft.fftfreq(ny,width/(ny-1))[:,None]
    k2=fx*fx+fy*fy
    band=((1-np.exp(-k2*4.0**2/2)) if highpass else 1)*np.exp(-k2*lowpass)
    return np.float32(np.fft.irfft2((-1j/(2*np.pi))*(fx*np.fft.rfft2(slope(x))+fy*np.fft.rfft2(slope(y)))*band/np.where(k2>0,k2,1),s=(ny,nx),axes=(0,1))*taper)


def run(data, output):
    manifest = json.loads((data/'manifest.json').read_text())
    if manifest.get('scope') != 'external_holdout_only':
        raise ValueError('Expected a prepared external holdout fixture')

    if not manifest.get("tiles"):
        raise ValueError("No prepared tiles")
    runs={}
    for spec in manifest['tiles']:
        name = spec['name']
        if Path(name).name != name:
            raise ValueError('Invalid tile name')
        source=data/(name+'.npz')
        with np.load(source,allow_pickle=False) as d:
            height,pits,stable,dark=[d[k] for k in ('height_mm','pits','stable','dark')]
        if (height.ndim != 2 or height.shape[0] != height.shape[1]
                or min(height.shape) < 4):
            raise ValueError('Expected a square, registered height tile')
        finite=np.isfinite(height)
        if not finite[stable | dark | (pits>0)].all():
            raise ValueError('Invalid scored reference height')
        inds=distance_transform_edt(~finite,return_distances=False,return_indices=True)
        height=height[tuple(inds)]
        grad_valid=binary_erosion(finite,border_value=1)
        for label,width in [('native',float(manifest['source_xy_mm_per_pixel'])*(height.shape[1]-1)),('expanded40',40.)]:
            gy,gx=np.gradient(height,width/(height.shape[0]-1),width/(height.shape[1]-1))
            nz=-1/np.sqrt(1+gx**2+gy**2)
            norms=np.stack([gx*nz,gy*nz,nz,grad_valid.astype(float)],axis=-1)
            baseline=normal_detail(norms,width,width)
            np.testing.assert_array_equal(baseline,oracle_integration(norms,width,.045))
            for name,delta in {'truth':height,'fixed_flat':np.zeros_like(height),'current':baseline,
                               'remove_lowpass':oracle_integration(norms,width,0.),
                               'remove_lowpass_and_slope_mask':oracle_integration(norms,width,0.,False),
                               'remove_all_filters':oracle_integration(norms,width,0.,False,False)}.items():
                zz,_=fit_normal_relief(np.full_like(delta,1.6),delta,1.6,1.2)
                key=label+'/'+name
                runs.setdefault(key,[]).append(dict(tile=spec['name'],fixture_sha256=sha(source),
                    metrics=profile_stats(zz,height,pits,stable,dark)))
    summary={}
    for key,items in runs.items():
        v=[x['metrics'] for x in items]
        a=np.concatenate([x['profiles_mm'] for x in v])
        summary[key]=dict(n=len(a),detected=int((a[:,1]<=-.03).sum()),mae_mm=float(abs(a[:,1]-a[:,0]).mean()),
                    median_mm=float(np.median(a[:,1])),false_cut_dark_rate=sum(x['dark_false_negative'] for x in v)/sum(x['dark_count'] for x in v))
    report = dict(
        scope='Measured-height-derived normals before CLI strength, not RGB prediction',
        scope_note='Expanded40 stretches XY to 40 mm but retains measured Z; diagnostic only.',
        manifest_sha256=sha(data/'manifest.json'), summary=summary, runs=runs)
    with output.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path, help='Prepared NASA benchmark directory')
    parser.add_argument('output', type=Path, help='New JSON report')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a new output')
    run(args.fixture, args.output)


if __name__ == '__main__':
    main()
