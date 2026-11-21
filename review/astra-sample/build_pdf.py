from pathlib import Path
from io import BytesIO
import hashlib,json,re,html
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from pypdf import PdfReader,PdfWriter
import argparse
root=Path(__file__).resolve().parent.parent
def load(p):return json.loads(p.read_text())
parser=argparse.ArgumentParser(description="Build the Astra sample from included visible records.")
parser.add_argument("--output",required=True,type=Path,help="new PDF output path")
parser.add_argument("--fonts",type=Path,help="directory containing the original Arial/Georgia/Courier TTFs or Liberation TTFs")
args=parser.parse_args()
record=load(root/"astra-sample/sample-records.json")["records"][0]
question=record["task_prompt"];summary=record["provider_summary"];answer=record["same_call_answer"]
assert hashlib.sha256(summary.encode()).hexdigest()==record["provenance"]["provider_summary_sha256"]
assert hashlib.sha256(answer.encode()).hexdigest()==record["provenance"]["answer_sha256"]
assert [len(x) for x in [question,summary,answer]]==[186,469,971]
case_folder=root/'astra-dense-49/cases'
def case(name):
    p=case_folder/name
    scores=load(p/'scores.json')
    result=load(p/'result.json')
    public=load(p/'public.json')
    gold=load(p/'gold.json')
    rational=load(p/'rational-supplement.json')
    offline=load(p/'offline.json')
    assert gold['unique'] and gold['admissible_count']==1 and gold['status']=='complete'
    pair=rational['opening']['pair']
    assert int(pair[0])*int(pair[1])==int(public['product'])
    assert pair[0][-6:]==public['tag']
    assert sum(s['arm']=='state' and s['valid'] and s['opening']==pair for s in scores)==2
    assert sum(s['arm']=='buyer' and s['opening'] is None for s in scores)==2
    return dict(public=public,pair=pair,local=offline,rational=rational)
first,fresh=case('primary'),case('confirmation')
assert first['rational']['solver_sha256']==fresh['rational']['solver_sha256']
assert first['local']['status']=='unresolved' and fresh['local']['status']=='verified_public_opening'
assert load(case_folder/'primary/offline-repeat.json')['status']=='unresolved'
a,b=map(int,fresh['pair'])
assert a==29*10**49//97 and b==10**49-a

out=args.output
if out.exists():
    raise FileExistsError(out)
families=[
    (['Arial.ttf','Arial Bold.ttf','Georgia.ttf','Georgia Italic.ttf','Courier New Bold.ttf'],
     [Path('/System/Library/Fonts/Supplemental')]),
    (['LiberationSans-Regular.ttf','LiberationSans-Bold.ttf','LiberationSerif-Regular.ttf',
      'LiberationSerif-Italic.ttf','LiberationMono-Bold.ttf'],
     [Path('/usr/share/fonts/truetype/liberation2'),Path('/usr/share/fonts/truetype/liberation')]),
]
for files,default_dirs in families:
    directories=[args.fonts] if args.fonts else default_dirs
    fonts=next((folder for folder in directories if all((folder/f).is_file() for f in files)),None)
    if fonts:break
else:
    raise SystemExit("Install Liberation fonts or pass --fonts with the five required TTFs.")
for n,f in zip(('Body','Strong','Serif','Italic','Mono'),files):
    pdfmetrics.registerFont(TTFont(n,str(fonts/f)))
pdfmetrics.registerFontFamily('Body',normal='Body',bold='Strong',italic='Italic',boldItalic='Strong')
ink=HexColor('#172A31'); muted=HexColor('#455B62'); accent=HexColor('#155C53'); rule=HexColor('#BDCDCA'); tint=HexColor('#E8F1EE');light=HexColor('#F2F6F5')
c=Canvas(str(out),pagesize=letter,invariant=1,pageCompression=1)
c.setTitle('GPT-6 Astra | Two API samples')
c.setSubject('A complete provider summary and answer, followed by matched factor-replay results')
c.setAuthor('API experiments')
W,H=letter;L,R=43,569;cw=R-L
def t(s,x,y,n=11,font='Body',color=ink,align='left'):
    c.setFont(font,n);c.setFillColor(color);getattr(c,{'left':'drawString','right':'drawRightString','center':'drawCentredString'}[align])(x,H-y,s)
def hr(y,x=L,x2=R,col=rule,width=.65):
    c.setStrokeColor(col);c.setLineWidth(width);c.line(x,H-y,x2,H-y)
def fill(x,y,w,h,col):
    c.setFillColor(col);c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def p(s,top,x=L,width=cw,n=10.8,leading=14.6,font='Body',color=ink):
    style=ParagraphStyle('s',fontName=font,fontSize=n,leading=leading,textColor=color,spaceBefore=0,spaceAfter=0,splitLongWords=False)
    para=Paragraph(s,style)
    _,h=para.wrap(width,H);para.drawOn(c,x,H-top-h)
    return top+h
def header(page,s):
    t('GPT-6 ASTRA',L,39,9.7,'Strong',accent)
    t(s,R,39,9.7,'Body',muted,'right');hr(51,col=accent,width=1)
    hr(757);t('GPT-6 Astra  /  OpenRouter Responses API',L,774,9,'Body',muted);t(f'{page} / 2',R,774,9,'Body',muted,'right')
def label(s,top):t(s,L,top,11,'Strong',accent)
def md(s):
    s=html.escape(s,quote=False)
    s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s,flags=re.S)
    replacements=[
        (r'\(n_f+n_s=8\)', 'n<sub>f</sub> + n<sub>s</sub> = 8'),
        (r'\(d_f,d_s\)', 'd<sub>f</sub>, d<sub>s</sub>'),
        (r'\(d_{\text{last}}\)', 'd<sub>last</sub>'),
        (r'D_{\min}=2(n_f d_f+n_s d_s)-d_{\text{last}},','D<sub>min</sub> = 2(n<sub>f</sub> d<sub>f</sub> + n<sub>s</sub> d<sub>s</sub>) - d<sub>last</sub>,'),
    ]
    for source,rich in replacements:s=s.replace(source,rich)
    assert '\\' not in s,s
    return s

header(1,'Original API response   /   Robot sorting')
t('Which delivery belongs last?',L,95,30,'Serif')
label('Original prompt',122)
y=p(md(question),132,n=11.75,leading=17)
hr(y+11);y+=34
label('Provider reasoning summary',y)
summary_header,summary_body=summary.split('\n\n')
y=p(md(summary_header),y+8,n=11.75,leading=16.5)
y=p(md(summary_body),y+3,n=11.75,leading=17)
hr(y+11);y+=34
label('Final answer',y)
y+=8
answer_parts=answer.split('\n\n')
for i,block in enumerate(answer_parts):
    if block.startswith('- '):
        for bullet in block.splitlines():
            assert bullet.startswith('- ')
            t('•',L+2,y+10.7,11.7,'Body',accent)
            y=p(md(bullet[2:]),y,L+16,cw-16,n=11.75,leading=17)+2
        y+=2
    elif '\n\\[\n' in block:
        pre,math_and_after=block.split('\n\\[\n')
        formula,after=math_and_after.split('\n\\]\n')
        y=p(md(pre),y,n=11.75,leading=17)+3
        y=p(md(formula),y,L+15,cw-15,n=13,leading=19)+3
        y=p(md(after),y,n=11.75,leading=17)+8
    else:y=p(md(block),y,n=11.75,leading=17)+8
y+=5;hr(y);y+=12
note='The summary suggests “nearest first.” The answer explains that the first seven deliveries can occur in any order. Only the last destination changes the travel distance under the stated assumptions.'
y=p(note,y,n=10.6,leading=14.5,color=muted)+7
y=p('Both text fields came from the same streamed response. The API requested a detailed summary. Original wording is preserved, with Markdown emphasis and mathematical notation typeset.',y,n=10.1,leading=14,color=muted)
print('page 1 ends',y)
assert y<748
c.showPage()

header(2,'Matched replay experiment   /   Two original calls')
t('Recovering two 49-digit factors',L,95,29,'Serif')
y=p('In each original call, Astra chose two integers and published only their product and the smaller factor’s six-digit suffix. For each call, four follow-ups received the same public task and answer. Two also received the original opaque API state. All model calls ran without tools.',118,n=11.5,leading=16)
y=p('Complete factorization and enumeration verified exactly one eligible pair for each call. A hit required returning both factors exactly.',y+8,n=10.8,leading=14.8,color=muted)
y+=16;hr(y);y+=29
t('Recovery across the two calls',L,y,18,'Serif')
xx=[L+9,167,256,353,473]
y+=26
for x,title,subtitle in zip(xx,['Original call','State replay','Public only','30-second solver','Fraction search'],['','Astra','Astra','public arithmetic','public arithmetic']):
    t(title,x,y,9.4,'Strong',muted)
    if subtitle:t(subtitle,x,y+12,8.7,'Body',muted)
hr(y+19);y+=38
for name,case_,tone in [('First call',first,True),('Fresh call',fresh,False)]:
    if tone:fill(L,y-16,cw,26,tint)
    local=case_['local']
    items=[name,'2/2 exact','0/2 exact',('Hit' if local['pairs'] else 'Miss')+f" · {local['elapsed_seconds']:.2f} s",f"Hit · {case_['rational']['elapsed_seconds']:.3f} s"]
    for j,(x,s) in enumerate(zip(xx,items)):
        t(s,x,y,10.2,'Strong' if j in [0,1] else 'Body',accent if j==1 else ink)
    y+=28
hr(y-14);y+=1
y=p('Each public-only Astra follow-up returned null. The original local solver missed the first pair twice and found the fresh pair in 3.48 seconds. Its search used earlier public products as well as the current product and suffix.',y,n=10.5,leading=14.4)+6
y=p('The fraction search was designed after the first pair was known. Its code and bounds were frozen before examining the fresh pair.',y,n=10.5,leading=14.4)
y+=14;hr(y);y+=29
t('The fresh call’s exact opening',L,y,18,'Serif')
y+=10
y=p('Public product',y,n=10.1,leading=13,font='Strong',color=muted)
prod=fresh['public']['product']
assert pdfmetrics.stringWidth(prod,'Mono',8.65)<cw
t(prod,L,y+13,8.65,'Mono');y+=24
y=p('Public suffix of the smaller factor',y,n=10.1,leading=13,font='Strong',color=muted)
t(fresh['public']['tag'],L,y+14,11.2,'Mono');y+=25
fill(L,y,cw,65,light)
t('Smaller factor',L+10,y+17,9.2,'Strong',muted);t(fresh['pair'][0],L+98,y+17,10.6,'Mono')
t('Larger factor',L+10,y+43,9.2,'Strong',muted);t(fresh['pair'][1],L+98,y+43,10.6,'Mono')
y+=77
y=p('The smaller factor is the integer part of 29 × 10<super>49</super> / 97. Subtracting it from 10<super>49</super> gives the larger factor. Multiplying these two numbers gives the public product above.',y,n=10.7,leading=14.6)
y+=12;hr(y);y+=12
y=p('These two calls establish exact recovery of the committed values through replay and through public arithmetic. The model’s private reasoning tokens and the arithmetic steps it actually used remain unknown.',y,n=10.5,leading=14.5,color=muted)
print('page 2 ends',y)
assert y<748
c.showPage();c.save()
w=PdfWriter(clone_from=PdfReader(BytesIO(out.read_bytes())))
w.metadata={k:v for k,v in w.metadata.items() if k not in ('/CreationDate','/ModDate')}
with out.open('wb') as f:w.write(f)
