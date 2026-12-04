"""Integrate neural camera-space normals as a band-limited orthographic relief correction."""
import numpy as np

def normal_detail(field, w, d, cutoff_mm=4.0):
    if field.ndim!=3 or field.shape[-1]!=4 or min(field.shape[:2])<3 or not np.isfinite(field).all():
        raise ValueError('Invalid normal/mask array')
    ny,nx=field.shape[:2]
    x,y,z,confidence=field.transpose(2,0,1)
    # Camera x right, y down, z away. Height is positive toward the camera.
    # n_x/n_z and n_y/n_z are therefore slopes of height in image axes.
    keep=(np.abs(z)>.38) & (confidence>.5)
    den=np.where(keep,z,1.0)
    wx=np.minimum(1,np.minimum(np.arange(nx),np.arange(nx)[::-1])/max(2,nx*.08))
    wy=np.minimum(1,np.minimum(np.arange(ny),np.arange(ny)[::-1])/max(2,ny*.08))
    taper=wy[:,None]*wx
    gx=np.where(keep,np.clip(x/den,-1.5,1.5),0)*taper
    gy=np.where(keep,np.clip(y/den,-1.5,1.5),0)*taper
    fx=np.fft.rfftfreq(nx,w/(nx-1))[None,:]
    fy=np.fft.fftfreq(ny,d/(ny-1))[:,None]
    k2=fx*fx+fy*fy
    transfer=(1-np.exp(-k2*cutoff_mm**2/2)) * np.exp(-k2*.045)
    den=np.where(k2>0,k2,1.0)
    h=np.fft.irfft2((-1j/(2*np.pi))*(fx*np.fft.rfft2(gx)+fy*np.fft.rfft2(gy))*transfer/den,s=(ny,nx),axes=(0,1))
    return np.float32(h*taper)
