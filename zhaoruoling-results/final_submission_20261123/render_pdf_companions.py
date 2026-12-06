"""Lightweight PDF companions from the editable DOCX/PPTX content.
Independent renderer; not claimed to be a native Office layout capture.
"""
from pathlib import Path
import io,json,os,sys,tempfile
from xml.sax.saxutils import escape
BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(Path(tempfile.gettempdir())/'ruoling_submission_build_deps_20261123'))
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table as DTable
from docx.text.paragraph import Paragraph as DParagraph
from pptx import Presentation
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle,Image,KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor,white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from PIL import Image as PILImage
for name,path in [('Calibri','calibri.ttf'),('Calibri-Bold','calibrib.ttf'),('Calibri-Italic','calibrii.ttf'),('Calibri-BoldItalic','calibriz.ttf')]:
 pdfmetrics.registerFont(TTFont(name,str(Path('LOCAL_ARTIFACT/Fonts')/path)))
pdfmetrics.registerFontFamily('Calibri',normal='Calibri',bold='Calibri-Bold',italic='Calibri-Italic',boldItalic='Calibri-BoldItalic')
chinese=None
for path in ('LOCAL_ARTIFACT/msyh.ttc','LOCAL_ARTIFACT/simsun.ttc'):
 if Path(path).exists():
  try:pdfmetrics.registerFont(TTFont('Chinese',path,subfontIndex=0));chinese='Chinese';break
  except Exception:pass
def clean(text):
 s=escape(text).replace('\n','<br/>')
 if chinese:s=s.replace('赵若伶','<font name="Chinese">赵若伶</font>')
 return s
NAVY=HexColor('#17364D');GRAY=HexColor('#526372')
styles={
 'Normal':ParagraphStyle('body',fontName='Calibri',fontSize=10.5,leading=13,spaceAfter=6,splitLongWords=True),
 'Title':ParagraphStyle('title',fontName='Calibri-Bold',fontSize=25,leading=29,spaceAfter=12,textColor=NAVY,keepWithNext=True),
 'Subtitle':ParagraphStyle('subtitle',fontName='Calibri',fontSize=13,leading=16,spaceAfter=9,textColor=GRAY,keepWithNext=True),
 'Heading 1':ParagraphStyle('h1',fontName='Calibri-Bold',fontSize=16,leading=19,spaceBefore=10,spaceAfter=8,textColor=NAVY,keepWithNext=True),
 'Heading 2':ParagraphStyle('h2',fontName='Calibri-Bold',fontSize=12,leading=15,spaceBefore=8,spaceAfter=6,textColor=NAVY,keepWithNext=True),
 'Caption':ParagraphStyle('caption',fontName='Calibri-Italic',fontSize=9,leading=11,spaceAfter=9,textColor=GRAY),
 'List Bullet':ParagraphStyle('bullet',fontName='Calibri',fontSize=10.5,leading=13,spaceAfter=6,leftIndent=12,bulletIndent=0),
 'cell':ParagraphStyle('cell',fontName='Calibri',fontSize=8.8,leading=11),
 'headercell':ParagraphStyle('headcell',fontName='Calibri-Bold',fontSize=8.8,leading=11,textColor=white)
}
def footer(c,d):
 c.saveState();c.setFont('Calibri',8);c.setFillColor(GRAY)
 c.drawString(57.6,770,'NORTHWESTERN FiO POLARIZATION TRACKING | RUOLING ZHAO')
 c.drawRightString(554.4,25,'Retrospective analysis | 23 November 2026 | '+str(d.page))
 c.restoreState()
exports=[]
for path in sorted(BASE.glob('*.docx')):
 target=path.with_suffix('.pdf');assert not target.exists(),target
 document=Document(path);story=[];children=list(document.element.body);i=0
 while i<len(children):
  element=children[i];i+=1
  if element.tag==qn('w:p'):
   para=DParagraph(element,document)
   if element.xpath('.//w:br[@w:type="page"]'):
    story.append(PageBreak());continue
   images=element.xpath('.//a:blip')
   if images:
    rid=images[0].get(qn('r:embed'));blob=document.part.related_parts[rid].blob
    with PILImage.open(io.BytesIO(blob)) as im:w,h=im.size
    width=min(486.,w);height=width*h/w
    image=Image(io.BytesIO(blob),width=width,height=height);group=[image]
    if i<len(children) and children[i].tag==qn('w:p'):
     nextp=DParagraph(children[i],document)
     if nextp.style.name=='Caption':
      group.append(Paragraph(clean(nextp.text),styles['Caption']));i+=1
    story.append(KeepTogether(group));continue
   text=para.text
   if not text.strip():continue
   style=styles.get(para.style.name,styles['Normal'])
   story.append(Paragraph(clean(text),style,bulletText='•' if para.style.name=='List Bullet' else None))
  elif element.tag==qn('w:tbl'):
   table=DTable(element,document);data=[]
   for ri,row in enumerate(table.rows):
    data.append([Paragraph(clean(cell.text),styles['headercell'] if ri==0 else styles['cell']) for cell in row.cells])
   widths=[float(cell.width)/12700 if cell.width else 496.8/len(table.columns) for cell in table.rows[0].cells]
   factor=min(1,496.8/sum(widths));widths=[w*factor for w in widths]
   t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
   t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[white,HexColor('#F3F6F9')]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),.5,NAVY)]))
   story.append(t);story.append(Spacer(1,5))
 pdf=SimpleDocTemplate(str(target),pagesize=(612,792),leftMargin=57.6,rightMargin=57.6,topMargin=51.84,bottomMargin=46.8,title=document.core_properties.title or path.stem,author='Ruoling Zhao')
 pdf.build(story,onFirstPage=footer,onLaterPages=footer)
 exports.append(dict(file=path.name,pdf=target.name,renderer='Independent ReportLab typesetting of DOCX paragraphs/tables/images; not native Word pagination'))
 print('Rendered '+target.name,flush=True)
# The slide renderer consumes source shapes, images and text; it does not execute PPTX.
presentation=Presentation(BASE/'02_Professor_Presentation.pptx')
target=BASE/'02_Professor_Presentation.pdf';assert not target.exists()
c=canvas.Canvas(str(target),pagesize=(960,540));c.setTitle('Professor presentation — Ruoling Zhao');c.setAuthor('Ruoling Zhao')
overflow=[]
def color(col):
 try:return HexColor('#'+str(col.rgb))
 except Exception:return NAVY
for sn,slide in enumerate(presentation.slides,1):
 for sh in slide.shapes:
  x=float(sh.left)/12700;y=540-float(sh.top+sh.height)/12700;w=float(sh.width)/12700;h=float(sh.height)/12700
  if sh.shape_type==13:
   c.drawImage(ImageReader(io.BytesIO(sh.image.blob)),x,y,w,h,mask='auto');continue
  try:
   if sh.fill.type==1:
    c.setFillColor(color(sh.fill.fore_color));c.roundRect(x,y,w,h,7,stroke=0,fill=1)
  except Exception:pass
  if not sh.has_text_frame:continue
  tf=sh.text_frame
  if not tf.text.strip():continue
  left=float(tf.margin_left)/12700;right=float(tf.margin_right)/12700;top=float(tf.margin_top)/12700;bottom=float(tf.margin_bottom)/12700
  top_y=y+h-top;available=h-top-bottom;used=0
  for pi,paragraph in enumerate(tf.paragraphs):
   size=float(paragraph.font.size)/12700 if paragraph.font.size else 20
   font='Calibri-Bold' if paragraph.font.bold else 'Calibri'
   style=ParagraphStyle('slide',fontName=font,fontSize=size,leading=size*1.1,textColor=color(paragraph.font.color))
   obj=Paragraph(clean(paragraph.text),style);pw,ph=obj.wrap(max(1,w-left-right),1000)
   obj.drawOn(c,x+left,top_y-used-ph);used+=ph
   if pi+1<len(tf.paragraphs):used+=float(paragraph.space_after)/12700 if paragraph.space_after else 0
  if used>available+2:overflow.append(dict(slide=sn,shape=sh.name,text=tf.text,used_points=used,available_points=available))
 c.showPage()
c.save();exports.append(dict(file='02_Professor_Presentation.pptx',pdf=target.name,renderer='Independent ReportLab render of slide geometry/text/images; not native PowerPoint rendering'))
record=dict(exports=exports,native_office_export_completed=False,native_export_limitation='Word COM opened generated documents but explicit layout/PDF export remained unresponsive. Only own exports were canceled gracefully; editable files preserved.',fallback_renderer='ReportLab 4.2.5; PDF content and page geometry checked independently',text_overflows=overflow)
(BASE/'review/OFFICE_EXPORT_REVIEW.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(dict(pdf_companions=len(exports),text_overflows=overflow)),flush=True)
