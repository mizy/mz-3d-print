"""@entry Assign relief levels to closed paths registered to the approved image.
No shading, neural prediction or prior depth enters the side portrait."""
from pathlib import Path
import sys,re,json
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt,gaussian_filter
p=Path(__file__).parent
trace=Path(sys.argv[1]).read_text()
head_src=Path(sys.argv[2]).read_text()
# Reuse unchanged closed outline/front and foliage paths through their data and
# polygon rasterizer, not the old photometric/NN height branch.
env={'np':np,'Image':Image,'ImageDraw':ImageDraw,'distance_transform_edt':distance_transform_edt,'re':re,'math':__import__('math')}
exec(trace[trace.index('front=['):trace.index('def detail(')],env,env)
base_path=env['person']; H,W=275,1386; q=np.zeros((H,W),float)
masks={}; records={}; palette={}
def cap(mask,h,rise):
 d=distance_transform_edt(mask,sampling=.22)
 return h*np.sin(np.pi*.5*np.clip(d/rise,0,1))
def form(name,svg,height,bevel=.54,zone='whole',kind='max'):
 if zone=='face':
  # Reuse reference coordinates in the face crop magnified 5x.
  points=[(640+x/5.,70+y/5.) for x,y in env['pathpts'](svg)]
  c=Image.new('1',(W,H));ImageDraw.Draw(c).polygon(points,fill=1); m=np.array(c)
 else:m=env['mask'](svg,(H,W))
 masks[name]=m;records[name]={'height_mm':height,'bevel_mm':bevel,'vector_closed':True,'type':kind,'coord':zone,'svg':svg}
 a=cap(m,height,bevel)
 if kind=='max':q[:]=np.maximum(q,a)
 elif kind=='sub':q[:]=np.maximum(0,q-a)
 elif kind=='add':q[:]=np.clip(q+a,0,.779)
# Continuous flower meadow uses the same clean closed silhouettes and heights.
for i,path in enumerate(env['left']):form('草叶与花茎 %02d'%(i+1),path,.35 if i==0 else .54,.68 if i else .84)
# Low profile hand, hair and shirt still form one continuous silhouette.
form('人物底形',base_path,.29,.64)
# Separate long hair locks. Explicit contours follow the strongest unshadowed line.
locked=[
 ('后部头发','M468 177 C445 144 469 112 492 99 C528 78 582 69 614 43 C658 8 686 13 713 28 C677 32 657 58 628 87 C591 124 536 131 493 153 C481 160 475 167 468 177 Z',.57),
 ('后侧透空','M474 158 C470 130 501 111 542 99 C566 92 586 86 604 68 C589 100 546 125 501 139 C490 145 482 151 474 158 Z',.27),
 ('长发束一','M456 229 C440 198 471 171 503 150 C539 130 591 119 622 85 C647 58 676 25 708 25 C666 57 649 113 603 145 C562 176 495 183 470 228 C465 237 463 244 463 250 C460 245 457 237 456 229 Z',.76),
 ('长发束二','M475 250 C472 227 486 202 516 189 C560 169 616 149 635 114 C657 103 663 82 663 71 C668 115 649 160 613 181 C576 199 538 206 520 231 C510 240 506 253 505 257 Z',.64),
 ('长发束三','M506 258 C510 234 532 211 569 204 C607 195 641 173 658 149 C670 134 673 106 671 96 C685 134 675 172 638 196 C612 216 577 224 553 246 C548 252 544 256 542 260 Z',.73),
 ('长发束四','M550 259 C557 242 576 228 601 217 C625 206 654 188 668 166 C679 149 684 135 682 127 C692 157 677 187 644 214 C619 235 595 244 581 260 Z',.61),
 ('头顶发量','M687 83 C686 54 697 32 722 23 C752 13 785 23 811 47 C829 67 836 90 822 116 C816 126 809 128 804 132 C808 104 787 89 768 78 C749 66 722 65 687 83 Z',.66),
 ('领口衣肩','M590 260 C598 238 620 218 646 211 C661 206 680 201 691 198 C718 200 746 209 767 238 L782 260 Z',.46),
 ('衣领','M681 162 C703 170 728 177 746 184 C752 195 746 205 736 208 C712 201 690 195 666 183 L671 170 Z',.66),
 ('手指和手掌','M758 260 C773 239 795 221 818 210 C829 203 853 204 857 210 C854 215 840 216 829 218 C848 216 853 220 851 224 C845 229 831 227 826 229 C847 228 849 233 842 237 C831 239 820 238 816 241 C836 239 836 246 825 250 C809 258 797 261 786 261 Z',.58)
]
for n,s,h in locked:
 if n=='后侧透空':form(n,s,h,.46,kind='sub')
 else:form(n,s,h,.63)
# Reuse the registered facial outline, iris/lash shapes from the approved close-up;
# only their closed Bézier contours are reused; numeric heights assigned here.
for key,n,h,r,kind in [('body','脸颊鼻梁与下颌',.54,.58,'max'),('orbit','上眼窝',.12,.46,'sub'),('iris','虹膜',.19,.29,'add'),('pupil','瞳孔',.13,.23,'sub'),('lash','上眼睑',.24,.25,'add')]:
 start=head_src.index(key+'=contour('); s=head_src[start:].split(chr(39),2)[1]
 form(n,s,h,r,'face',kind)
# Fringe crosses the forehead and occludes the cheek as in the reference.
form('额前发束','M725 151 C708 136 705 99 726 76 C749 48 789 33 808 53 C803 70 788 83 764 93 C751 108 744 130 744 146 C738 155 731 154 725 151 Z',.775,.57)
form('尖耳','M644 69 C667 75 698 87 716 100 C726 109 722 124 717 126 C698 124 662 88 644 69 Z',.68,.49)
form('耳内','M666 80 C679 86 700 97 708 107 C711 111 708 116 705 116 C693 109 674 91 666 80 Z',.15,.34,kind='sub')
form('耳坠','M705 124 C711 125 712 131 708 134 C710 141 716 147 713 152 C710 158 701 154 700 149 C699 143 703 138 704 133 C701 130 701 127 705 124 Z',.72,.36)
for n,s,h,r in [
 ('眉线','M696 119 C730 119 759 136 784 157 L781 164 C754 146 727 129 696 126 Z',.17,.27),
 ('鼻翼','M826 383 C817 391 810 392 800 398 L801 405 C813 399 824 396 829 389 Z',.18,.23),
 ('唇缝','M683 431 C700 438 718 445 738 446 L737 455 C720 454 696 444 683 439 Z',.22,.23),
 ('下眼沿','M649 230 C644 250 657 267 684 280 C685 282 693 280 700 277 L704 282 C695 290 679 286 669 279 C653 269 642 251 644 234 Z',.16,.24),
]:
 form(n,s,h,r,'face','sub' if n!='眉线' else 'add')
for j,(x,y,petals,b) in enumerate(env['flowers']['left']):
 for t,elt in enumerate(petals):
  height,m=env['petal']((H,W),elt,(x,y),.22,.22)
  q=np.maximum(height,q);masks[f'花{j+1}瓣{t+1}']=m
  records[f'花{j+1}瓣{t+1}']={'height_target_mm':.63,'vector_closed':True,'type':'petal_axis_registration','center_axes_angle':elt}
 Y,X=np.ogrid[:H,:W]
 a=np.sqrt(np.maximum(0,1-(X-x)**2/b**2-(Y-y)**2/b**2))*.76
 q=np.maximum(a,q)
out=np.clip(gaussian_filter(q,.28),0,.779)
np.save(p/'left-face-final.npy',out.astype('float32'))
Image.fromarray((out/.779*65535).astype('uint16')).save(p/'assigned_heights_16bit.png')
(p/'closed_region_heights.json').write_text(json.dumps({'method':'closed SVG-form contours + explicitly assigned heights, no neural model','registered_isotropic_mm_per_pixel':.22,'regions':records},ensure_ascii=False,indent=2)+'\n')
