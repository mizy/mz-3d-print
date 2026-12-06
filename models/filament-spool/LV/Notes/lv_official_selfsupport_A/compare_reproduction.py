from pathlib import Path
import cadquery as cq,json,hashlib
D=Path(__file__).parent;rows=[]
a=D/'candidate_rev3/LV_OFFICIAL_SELF_SUPPORT_A.step';b=D/'regenerated_from_saved_source/LV_OFFICIAL_SELF_SUPPORT_A.step';aa=sorted(cq.importers.importStep(str(a)).val().Solids(),key=lambda s:s.Center().x);bb=sorted(cq.importers.importStep(str(b)).val().Solids(),key=lambda s:s.Center().x)
for x,y in zip(aa,bb):
 r={'candidate_valid':x.isValid(),'regenerated_valid':y.isValid(),'candidate_volume':x.Volume(),'regenerated_volume':y.Volume(),'volume_delta':y.Volume()-x.Volume(),'faces':[len(x.Faces()),len(y.Faces())]};assert r['candidate_valid'] and r['regenerated_valid'] and abs(r['volume_delta'])<1e-7;rows.append(r)
out={'candidate_sha256':hashlib.sha256(a.read_bytes()).hexdigest(),'regenerated_sha256':hashlib.sha256(b.read_bytes()).hexdigest(),'step_metadata_can_change_hash':True,'parts':rows};(D/'reproduction_validation.json').write_text(json.dumps(out,indent=2));print(out)
