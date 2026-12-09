"""Relief forms traced in pixels of the unwarped confirmed left crop.
Closed paths define occlusion and rest heights. Medial distances create area
curvature; local source contrast modifies the slopes, never the silhouette."""
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np, re,json
from scipy.ndimage import distance_transform_edt as edt,gaussian_filter as gf,maximum_filter
from scipy.spatial import cKDTree
p=Path(__file__).parent
img=np.asarray(Image.open(p/'leftref.png').convert('L'),float)/255
H,W=img.shape
Y,X=np.mgrid[:H,:W]
a=np.load(p/'landscape.npy').astype(float)
# Rebuild the character and hand-held flower; retain all distant foliage.
a[13:261,446:946]=0
# Preserve the landscape where it rises near either shoulder.
base=np.load(p/'landscape.npy')
for xa,xb,direction in [(438,454,-1),(931,956,1)]:
 weight=np.linspace(0,1,xb-xa)[::direction]**2
 a[145:261,xa:xb]=base[145:261,xa:xb]*weight
rec={}
def bez(A,B,C,D,n=36):
 t=np.linspace(0,1,n)[:,None]; A,B,C,D=map(np.array,[A,B,C,D])
 return (1-t)**3*A+3*(1-t)**2*t*B+3*(1-t)*t*t*C+t**3*D
def path(s):
 j=0; t=re.findall(r'[MCLZ]|-?\d+(?:\.\d+)?',s); out=[]
 def pt():
  nonlocal j
  q=[float(k) for k in t[j:j+2]];j+=2;return q
 while j<len(t):
  c=t[j];j+=1
  if c in 'ML':out.append(pt())
  elif c=='C': b,c,d=pt(),pt(),pt();out.extend(bez(out[-1],b,c,d)[1:].tolist())
  elif c=='Z':out.append(out[0])
 return out
def field(s):
 pts=np.asarray(path(s));scale=4
 lo=np.maximum(np.floor(pts.min(0)).astype(int)-3,0)
 hi=np.minimum(np.ceil(pts.max(0)).astype(int)+4,(W,H))
 w,h=hi-lo
 out=Image.new('1',(w*scale,h*scale));ImageDraw.Draw(out).polygon([tuple(v) for v in scale*(pts-lo)],fill=1)
 mask=np.asarray(out)
 d=(edt(mask)-edt(~mask))/scale
 dm=np.zeros((H,W));dm[lo[1]:hi[1],lo[0]:hi[0]]=np.maximum(0,d.reshape(h,scale,w,scale).mean((1,3)))
 return dm
def dome(s,floor,rise,band=15,replace=False):
 d=field(s); m=d>0
 # Shallow rounded bevel at the perimeter; sustained curvature to the medial axis.
 med=maximum_filter(d,size=2*band+1)
 r=np.clip(d/np.maximum(med,2.4),0,1)
 g=np.sqrt(np.maximum(0,2*r-r*r))
 aa=np.clip(d/1.70,0,1); aa=aa*aa*(3-2*aa)
 h=floor+rise*g
 if replace:a[:]=np.where(m,a*(1-aa)+aa*h,a)
 else:a[:]=np.maximum(a,aa*h)
 rec[len(rec)]={'path':s,'edge_mm':floor,'curve_rise_mm':rise,'scale_px':band,'overlays':replace}
 return m
def detail(s,dh,w):
 z=cKDTree(path(s)).query(np.c_[X.ravel(),Y.ravel()],workers=2)[0].reshape(H,W)
 a[:]+=dh*np.exp(-.5*(z/w)**2)
 rec[len(rec)]={'path':s,'line_height_delta_mm':dh,'line_gaussian_sigma_px':w}
# Closed structural layers, back to front.
dome('M476 257 C450 228 460 195 463 183 C450 162 456 136 467 125 C501 83 555 78 591 62 C626 46 633 27 656 22 C680 8 698 19 705 27 C733 12 773 24 802 43 C833 62 841 95 824 123 C817 147 797 154 774 171 C750 177 743 181 736 198 C743 219 765 241 776 260 Z',.17,.24,27)
dome('M475 176 C442 147 469 114 490 101 C522 80 568 75 600 57 C581 79 558 86 523 98 C492 111 475 131 474 155 Z',.27,.47)
dome('M451 244 C452 218 463 181 492 158 C513 142 551 130 579 109 C605 87 625 48 655 33 C669 26 690 23 702 30 C676 48 664 68 648 92 C626 127 600 148 559 159 C520 169 480 195 471 245 C468 250 468 253 466 257 C460 254 455 250 451 244 Z',.32,.76,23)
dome('M469 256 C474 233 474 220 493 200 C518 176 552 161 589 149 C625 134 645 113 660 83 C657 112 647 142 612 166 C581 187 538 193 514 220 C500 235 500 246 496 261 Z',.18,.57,23)
dome('M503 260 C503 232 520 209 548 196 C580 180 622 172 642 149 C655 135 663 119 663 102 C667 134 659 157 636 178 C607 201 579 205 556 230 C545 241 538 251 535 261 Z',.36,.69,25)
dome('M545 260 C549 236 576 219 600 204 C640 183 663 164 664 131 C669 154 662 178 646 198 C627 220 594 230 583 261 Z',.23,.47)
dome('M576 260 C596 235 613 215 640 201 C672 182 700 182 725 198 C750 215 766 237 774 260 Z',.24,.48,25)
dome('M604 260 C622 235 642 217 667 211 C689 205 716 207 721 227 C729 241 737 250 750 260 Z',.36,.51,23)
dome('M672 181 C681 165 690 149 691 124 C700 114 717 115 734 135 L756 169 C744 169 737 175 736 188 C709 184 685 185 672 181 Z',.27,.39,17)
# Upper hair volume. Split locks at occlusion seams visible in the design.
dome('M684 63 C682 36 709 22 738 21 C769 19 799 38 815 57 C830 76 837 103 820 133 C810 143 798 137 790 128 C794 108 795 92 777 76 C747 57 717 68 701 86 Z',.33,.67,19)
dome('M702 40 C729 29 758 37 781 45 C787 52 787 59 781 65 C752 67 726 65 702 56 Z',.44,.48,14,True)
dome('M685 42 C697 41 704 48 718 55 C731 63 745 66 759 67 C762 79 748 91 738 90 C718 85 698 69 685 42 Z',.47,.48,14,True)
dome('M681 51 C682 72 697 91 713 99 C729 103 744 92 748 83 C729 84 706 74 681 51 Z',.43,.45,13,True)
# Facial silhouette exactly on the profile, rather than the edge of its shadow.
skin=dome('M742 74 C752 63 779 50 802 58 C822 70 824 93 815 109 C814 116 809 120 807 125 C805 135 804 140 807 144 C805 148 797 149 794 152 C790 156 790 162 783 165 C775 172 771 178 768 179 C761 180 749 173 736 168 C721 164 712 148 712 130 C710 107 726 91 742 74 Z',.26,.53,18,True)
def bump(x,y,rx,ry,h):
 a[:]+=skin*h*np.exp(-.5*((X-x)/rx)**2-.5*((Y-y)/ry)**2)
bump(782,139,21,12,.185);bump(802,136,6,14,.20);bump(761,169,14,5,.09)
bump(772,115,13,5,-.15);bump(790,140,16,24,-.095)
# Ear, tied ribbon, fringe and far lock. Distinct rounded masses rather than an engraved line.
dome('M645 70 C671 74 694 80 716 91 C737 101 739 116 730 124 C722 133 708 125 699 118 C684 107 664 90 645 70 Z',.39,.47,11,True)
dome('M655 76 C679 82 699 88 709 96 C700 99 697 104 701 112 C684 104 670 89 655 76 Z',.34,.13,10,True)
dome('M680 45 C683 39 692 27 703 23 C708 21 710 24 707 28 C700 35 695 44 688 48 C684 50 680 49 680 45 Z',.58,.51,8)
dome('M742 147 C724 143 718 123 719 107 C718 86 733 65 751 52 C768 39 796 31 808 47 C820 63 804 86 789 92 C785 93 780 94 778 95 C781 90 790 85 795 77 C775 80 760 92 753 105 C745 116 742 129 746 139 C746 143 745 145 742 147 Z',.54,.65,21,True)
dome('M754 111 C755 93 772 69 791 56 C800 49 806 51 809 56 C807 67 799 77 791 82 C788 85 781 89 774 91 C765 98 758 103 754 111 Z',.58,.44,15,True)
dome('M808 60 C823 68 830 89 825 107 C823 118 815 126 809 134 C811 120 817 106 819 90 C820 78 814 67 808 60 Z',.47,.47,11,True)
# Jewelry and face detail, traced at native size.
dome('M704 124 C706 121 710 121 711 124 C713 127 711 131 709 132 C713 142 715 148 710 152 C704 155 701 150 703 145 C704 141 705 137 707 132 C703 130 703 127 704 124 Z',.49,.42,8)
dome('M772 112 C777 112 783 114 784 118 C783 124 781 128 779 128 C774 126 769 123 769 119 C769 117 770 114 772 112 Z',.56,.18,6)
detail('M759 106 C766 108 780 111 787 117',-.34,1.18)
detail('M760 106 C764 107 764 110 764 113',-.23,.86)
detail('M768 111 C768 112 766 113 766 115',-.18,.85)
detail('M772 114 C770 118 771 121 775 124',-.14,1.2)
detail('M782 118 C782 121 780 124 778 125',-.10,.88)
detail('M764 102 C770 102 779 105 785 110',-.085,.90)
detail('M776 94 C784 95 792 98 797 101',-.22,1.04)
detail('M808 124 C804 124 802 127 803 130',-.25,1.06)
detail('M785 156 C788 157 791 158 795 158',-.24,1.00)
# Collar proper, buckle and folds; first large, gently curved fabric surfaces.
dome('M681 163 C697 165 718 179 741 183 C749 185 751 195 745 204 C742 208 737 208 729 205 C706 198 686 194 669 186 C674 181 677 171 681 163 Z',.42,.35,14,True)
detail('M681 168 C699 175 714 180 733 187',.11,1.55)
detail('M672 186 C689 191 710 199 728 202',.12,1.55)
dome('M729 192 C730 185 739 183 744 187 C750 190 748 200 745 204 C740 211 732 208 729 203 C727 201 727 196 729 192 Z',.60,.40,9)
dome('M733 192 C736 188 741 190 742 193 C744 200 740 204 736 203 C733 201 732 197 733 192 Z',.53,.13,7,True)
detail('M744 209 C750 218 753 225 749 231',.12,1.7)
detail('M696 216 C701 231 710 246 723 253',-.075,2.5)
# Hand: reproduce fingertip silhouette, with separate convex planes and short creases.
dome('M758 259 C770 251 781 242 785 232 C793 220 810 211 827 207 C835 204 841 202 844 204 C850 205 859 208 860 211 C860 216 849 215 841 213 C833 215 824 219 821 222 C830 220 847 218 852 222 C856 225 853 230 849 230 C837 228 831 229 825 231 C833 230 845 230 847 235 C847 239 844 242 840 241 C832 239 827 239 822 241 C829 241 839 241 839 245 C839 249 834 250 828 249 C823 248 817 251 813 254 C804 258 791 261 780 261 Z',.32,.60,14)
detail('M827 225 C836 224 843 221 850 226',.13,1.9)
detail('M823 233 C830 232 839 234 844 237',.10,1.65)
detail('M827 243 C831 242 836 244 838 246',.10,1.55)
detail('M821 227 C832 225 839 226 849 230',-.11,1.02)
detail('M824 237 C834 235 838 236 843 241',-.11,1.02)
# The four actual petals, stamens, arching stems and the right bud.
dome('M872 181 C883 187 892 216 891 258 L887 259 C891 232 880 201 869 184 Z',.24,.47,9)
dome('M889 260 C906 249 911 222 924 211 L929 212 C918 230 911 253 898 261 Z',.24,.41,9)
for s in [
'M850 165 C833 162 833 152 842 147 C852 140 865 141 868 148 C872 159 859 169 850 165 Z',
'M863 170 C864 159 869 154 877 151 C884 146 897 148 904 154 C910 162 895 171 880 174 C873 175 868 174 863 170 Z',
'M853 180 C848 186 839 191 828 189 C820 189 813 184 818 175 C827 161 839 163 851 169 C856 172 856 176 853 180 Z',
'M851 189 C859 182 876 174 885 173 C896 170 899 180 892 187 C879 194 861 198 851 194 C848 193 848 191 851 189 Z',
'M922 221 C914 212 921 198 930 194 C936 189 939 195 937 203 C935 212 930 220 922 221 Z']:
 dome(s,.33,.61,13)
for x,y,r in [(855,168,2.5),(861,171,2.7),(855,175,2.5),(864,175,2.2)]:
 m=((X-x)**2+(Y-y)**2)/r**2
 a[:]=np.maximum(a,np.sqrt(np.maximum(0,1-m))*.99)
# Original crop supplies local curvature clues only; edge/shadow contrast is not
# converted into duplicate engraved lines. Suppress this trim at silhouettes.
support=np.clip(edt(a>.11)/4,0,1)
contrast=np.clip((gf(img,.85)-gf(img,6))*.73,-.063,.063)
a=np.clip(gf(a+contrast*support,.64),0,1.23)
# Foreground grass + ground plane keep the original floor transition.
a[-14:]=np.maximum(a[-14:],base[-14:])
# Low sweeping foreground line is a single rounded form across the wall.
dome('M23 265 C72 263 92 241 142 236 C183 230 214 250 260 245 C299 240 338 213 379 223 C435 235 453 263 532 261 C633 259 738 256 843 258 C929 260 971 225 1019 223 C1074 221 1122 257 1181 245 C1230 234 1250 214 1291 221 C1326 224 1352 239 1370 246 C1331 234 1309 234 1285 234 C1247 234 1218 256 1184 254 C1118 265 1071 234 1018 233 C970 237 932 268 847 264 C732 266 633 266 534 267 C455 271 420 247 379 233 C339 224 299 249 259 253 C214 257 182 242 142 245 C94 249 67 268 23 265 Z',.17,.33,14)
a[:]=gf(a,.23)
np.save(p/'left-face-final.npy',a.astype('float32'))
(p/'sculpt_paths.json').write_text(json.dumps({'source_crop_px':[24,515,1410,790],'mm_per_pixel':.22,'paths':rec,'curvature':'closed contour, normalized medial distance with rounded interior; source local shading trim max 0.063 mm'},indent=2)+'\n')
# Thickness-preserving curvature pass on the existing flower-only panels.
for side in ('front','right'):
 z=np.load(p/(side+'.npy'));r=np.asarray(Image.open(p/(side+'ref.png')).convert('L').resize((z.shape[1],z.shape[0])),float)/255
 detail=np.clip((gf(r,.8)-gf(r,4))*1.2,-.055,.075)
 z=np.clip(z+detail*np.clip(edt(z>.15)/3,0,1),0,.82)
 np.save(p/(side+'.npy'),z.astype('float32'))
