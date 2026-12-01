"""Assemble the single offline project entry from exact lower/upper STEP review data."""
import gzip,json
def render(root,src,d):
 upper=root/'Upper-Single-Bay'
 if upper.is_dir():
  u=json.loads(gzip.decompress((upper/'QA'/'review-data.json.gz').read_bytes()))
  for k,v in u['parts'].items():
   if k in ('paddle','drawer'):continue
   d['parts']['upper_'+k]=dict(v,href='Upper-Single-Bay/STEP/'+v['name'],title='上层 · '+v['title'])
  for p in u['panels']:
   if p['mesh'] not in ('paddle','drawer'):
    d['panels'].append(dict(p,id='upper_'+p['id'],mesh='upper_'+p['mesh'],title='上层 · '+p['title']))
  for t in u['trays']:
   d['trays'].append(dict(t,id='upper_'+t['id'],mesh='upper_'+t['mesh'],title='上层 · '+t['title']))
  d['trays'].append(dict(id='upper_assembly',mesh='upper_assembly',title='上层 · 闭合总成'))
  for k,v in u['print'].items():
   d['print'][k]=dict(v,href='Upper-Single-Bay/'+v['href'])
 draft=root/'Top-Drop-Review'
 fragment=''
 if draft.is_dir():
  u=json.loads(gzip.decompress((draft/'QA'/'review-data.json.gz').read_bytes()))
  drawing_ids={p['id'] for p in u['panels']}
  for k,v in u['parts'].items():
   d['parts']['drop_'+k]=dict(v,href='Top-Drop-Review/STEP/'+v['name'])
   if k not in drawing_ids:d['trays'].append(dict(id='drop_'+k,mesh='drop_'+k,title=v['title']))
  for p in u['panels']:
   d['panels'].append(dict(p,id='drop_'+p['id'],mesh='drop_'+p['mesh']))
  fragment=(draft/'Source'/'review.inc').read_text()
 t=(src/'slot-template.html').read_text().replace('<!-- TOP_DROP_SLOT -->',fragment)
 return (t.replace('<!-- DATA_SLOT -->',json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
  .replace('<!-- MZ_VIEWER_SLOT -->',(src/'mz-viewer.runtime.js').read_text().replace('四偏心轮 · 关合总成','卡槽骨架 · 关合总成'))
  .replace('<!-- FEA_SLOT -->',(root/'FEA'/'review.inc').read_text()))
