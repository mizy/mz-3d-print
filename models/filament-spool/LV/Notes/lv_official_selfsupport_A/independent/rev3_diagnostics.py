from pathlib import Path
import zipfile,json,subprocess,time
D=Path(__file__).parent;src=D/'slice_lv_rev3';import sys;mode=sys.argv[1];out=D/('slice_lv_rev3_'+mode);out.mkdir(exist_ok=True)
for part in ['wide','narrow']:
 while not (src/'slice_reports.json').exists() or not any(r.get('part')==part and 'slice_returncode' in r for r in json.loads((src/'slice_reports.json').read_text())):time.sleep(5)
 p=out/f'{part}.3mf'
 with zipfile.ZipFile(src/f'{part}.3mf') as a,zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as b:
  for n in a.namelist():
   data=a.read(n)
   if n=='Metadata/project_settings.config':
    q=json.loads(data)
    if mode=='auto':q['enable_support']='1'
    elif mode=='low':q.update({'sparse_infill_density':'5%','top_shell_layers':'3','top_shell_thickness':'0.6','bottom_shell_layers':'3','bottom_shell_thickness':'0.6'})
    else:raise ValueError(mode)
    data=json.dumps(q).encode()
   b.writestr(n,data)
 target=out/part;target.mkdir(exist_ok=True)
 with open(out/f'{part}.log','w') as f:
  r=subprocess.run(['/Applications/BambuStudio.app/Contents/MacOS/BambuStudio','--datadir',str(out/('data_'+part)),'--orient','0','--arrange','0','--slice','1','--outputdir',str(target),'--export-3mf','sliced.3mf',str(p)],stdout=f,stderr=f)
 print(part,r.returncode,flush=True)
