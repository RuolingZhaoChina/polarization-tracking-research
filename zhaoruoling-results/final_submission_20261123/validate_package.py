"""Final package review: numeric consistency, OOXML/PDF/image checks and preservation."""
from pathlib import Path
import csv,hashlib,json,os,re,subprocess,sys,tempfile,xml.etree.ElementTree as ET,zipfile
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
sys.path.insert(0,str(Path(os.environ.get('RUOLING_DOC_BUILD_DEPS',str(Path(tempfile.gettempdir())/'ruoling_submission_build_deps_20261123')))))
from docx import Document
from pptx import Presentation
from PIL import Image
from pypdf import PdfReader
import fitz

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for x in iter(lambda:f.read(1048576),b''):h.update(x)
 return h.hexdigest()
def csvrows(p):
 with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def js(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def doc_text(p):
 d=Document(p);return '\n'.join(d.element.xpath('.//w:t/text()'))

record=js(BASE/'EVIDENCE_VALIDATION.json');assert record['passed']
claims=[]
rolling=csvrows(BASE/'appendix/analysis_only/tables/32_pooled_and_macro.csv');pairs=csvrows(BASE/'appendix/analysis_only/tables/33_seven_matched_development_comparisons.csv');dev=csvrows(BASE/'appendix/analysis_only/tables/33_deployment_seed_descriptives.csv')
report=doc_text(BASE/'01_Research_Report.docx');summary=doc_text(BASE/'03_Executive_Summary.docx')
assert all(x in report for x in ('33/90','selected-development','Random-H','Partially verified','Ruoling Zhao'))
for r in rolling:
 for k in ('mean_deg','p95_deg','recording_macro_mean_deg'):
  expected=f'{float(r[k]):.4f}';assert expected in report;claims.append(dict(claim='Experiment32 '+k+' stride'+r['stride_rows'],source='appendix/analysis_only/tables/32_pooled_and_macro.csv',value=expected,report_verified=True))
for r in pairs:
 for k in ('raw_macro_mean_deg','pretrained_h_macro_mean_deg','delta_macro_mean_deg'):
  expected=f'{float(r[k]):.3f}';assert expected in report;claims.append(dict(claim='Experiment33 '+k+' '+r['deployment']+' seed'+r['seed'],source='appendix/analysis_only/tables/33_seven_matched_development_comparisons.csv',value=expected,report_verified=True))
a=next(r for r in rolling if r['stride_rows']=='50');b=next(r for r in rolling if r['stride_rows']=='250')
for key in ('mean_deg','p95_deg'):
 value=f'{100*(1-float(a[key])/float(b[key])):.2f}%';assert value in report and value in summary
for r in dev:
 if r['quantity'] in ('Raw','Pretrained-H'):
  assert f'{float(r["mean_of_seed_macro_deg"]):.3f}' in report
  if r['sample_sd_across_seeds_deg']:assert f'{float(r["sample_sd_across_seeds_deg"]):.3f}' in report
with (BASE/'review/CLAIM_VERIFICATION.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(claims[0]));w.writeheader();w.writerows(claims)
# Inspect all package images and SVG markup without altering source figures.
images=[]
for p in [*BASE.glob('appendix/**/figures/*.png'),*BASE.glob('assets/*.png')]:
 with Image.open(p) as im:assert im.width>=500 and im.height>=250;dims=im.size;im.verify()
 images.append(dict(file=str(p.relative_to(BASE)),width=dims[0],height=dims[1]))
for p in [*BASE.glob('appendix/**/figures/*.svg'),*BASE.glob('assets/*.svg')]:ET.parse(p)
# OOXML packages must be readable, macro-free and correctly attributed.
for p in [*BASE.glob('*.docx'),*BASE.glob('*.pptx')]:
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  assert not any('vbaProject' in n for n in z.namelist())
  assert 'Ruoling Zhao' in z.read('docProps/core.xml').decode('utf-8')
prs=Presentation(BASE/'02_Professor_Presentation.pptx');assert len(prs.slides)==8
slide_source=js(BASE/'review/SLIDE_CONTENT.json')
for i,s in enumerate(prs.slides):assert s.notes_slide.notes_text_frame.text==slide_source[i]['speaker_notes']
script=(BASE/'04_Five_Minute_Speaking_Script.txt').read_text(encoding='utf-8')
for item in slide_source:assert item['speaker_notes'] in script
# PDF extraction and rendered page geometry, including all report/appendix pages.
pdfinfo=[];bounds=[];renderdir=BASE/'review/report_previews';renderdir.mkdir(exist_ok=True)
for path in sorted(BASE.glob('*.pdf')):
 reader=PdfReader(path);page_text=[p.extract_text() or '' for p in reader.pages];assert all(len(t.strip())>=20 for t in page_text)
 if path.name=='02_Professor_Presentation.pdf':assert len(reader.pages)==8
 document=fitz.open(path)
 for i,page in enumerate(document):
  for block in page.get_text('dict')['blocks']:
   for line in block.get('lines',[]):
    for span in line.get('spans',[]):
     box=span['bbox']
     if box[0]<-1 or box[1]<-1 or box[2]>page.rect.width+1 or box[3]>page.rect.height+1:bounds.append(dict(file=path.name,page=i+1,text=span['text'],bbox=box))
  if path.name in ('01_Research_Report.pdf','03_Executive_Summary.pdf','05_Results_Appendix_Guide.pdf'):
   page.get_pixmap(matrix=fitz.Matrix(1,1),alpha=False).save(renderdir/(path.stem+'_page'+str(i+1).zfill(2)+'.png'))
 pdfinfo.append(dict(file=path.name,pages=len(reader.pages),extracted_characters=sum(map(len,page_text))))
 document.close()
assert len(pdfinfo)==5,'Five PDF companions expected'
assert not bounds,'Rendered PDF text outside page bounds'
office=js(BASE/'review/OFFICE_EXPORT_REVIEW.json');assert not office['text_overflows'],'PowerPoint text overflow must be fixed'
# Check all copied inputs and the protected source snapshot again after rendering.
changed=[p for p,v in record['original_input_snapshots'].items() if sha(p)!=v['sha256']];assert not changed
for row in csvrows(BASE/'reproducibility/COPIED_ARTIFACT_PROVENANCE.csv'):assert sha(BASE/row['package_path'])==row['sha256']
assert sha(ROOT/'.git/index')==record['git_index_sha256_before']
status=subprocess.check_output(['git','status','--porcelain=v1'],cwd=ROOT,env=dict(os.environ,GIT_OPTIONAL_LOCKS='0'),text=True)
assert status==record['git_status_before'],'Unexpected Git status changes beyond the existing final-submission folder'
for p in BASE.rglob('*'):
 if p.is_file():assert p.suffix.lower() not in ('.mat','.npy','.pt','.safetensors','.exe','.dll'),str(p)
result=dict(passed=True,numerical_claims_checked=len(claims),source_tables=41,source_figure_sets=13,presentation_charts=2,images_verified=images,pdf_files=pdfinfo,text_outside_pdf_bounds=bounds,powerpoint_text_overflows=office['text_overflows'],source_snapshot_files_rehashed=len(record['original_input_snapshots']),original_files_changed=changed,git_index_unchanged=True,git_status_unchanged=True,no_raw_data_or_checkpoint_payloads_bundled=True,script_notes_match=True,speaking_pacing=js(BASE/'review/BUILD_RECORD.json'),training_updates=0,new_model_predictions=0,features_extracted=0)
(BASE/'review/FINAL_REVIEW.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(dict(passed=True,pdfs=pdfinfo,verified_claims=len(claims),source_snapshot_files_rehashed=len(record['original_input_snapshots']))),flush=True)
