from pathlib import Path
import json
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

import argparse
parser=argparse.ArgumentParser(description="Rebuild the executed-step sample from the included visible records.")
parser.add_argument("--output",required=True,type=Path,help="new PDF output path")
parser.add_argument("--fonts",type=Path,help="directory containing Arial/Georgia/Courier or Liberation TTFs")
args=parser.parse_args()
root=Path(__file__).resolve().parent
out=args.output
if out.exists():
    raise FileExistsError(out)
def load(rel):
    return json.loads((root/rel).read_text())
def message(rel):
    d=load(rel)
    return d['assistant_messages'][0]
donor=load('runs/shell-python3/response.json')
logs=donor['tool_executions']
assert len(logs)==2 and all(l['exit_code']==0 for l in logs)
rows=json.loads(logs[0]['stdout'])
assert all((x**3+37*x+11)%65537==s for x,s in rows)
best=max(range(len(rows)),key=lambda i:rows[i][1])
chosen,points=rows[best]
assert (best+1,chosen,points)==(3,474413360,35476)
assert str((chosen**5+17*chosen+23)%97)==logs[1]['stdout']==message('runs/shell-python3/response.json')=='85'
scores=load('scores.json')
example={}
for arm,hits in [('state',3),('buyer',0)]:
    arm_scores=[s for s in scores if s['arm']==arm]
    assert len(arm_scores)==3 and sum(s['exact_operand'] for s in arm_scores)==hits
    texts=[message('runs/'+s['sample']+'/response.json') for s in arm_scores]
    assert len(set(texts))==1
    example[arm]=texts[0]
    assert all(s['output']['row'] is None for s in arm_scores)
assert len([r for r in scores if r['arm']=='receipt' and not r['exact_operand']])==1
assert json.loads(message('runs/receipt-both-posthoc/response.json'))=={'row':3,'x':chosen,'score':points}
families=[
    (['Arial.ttf','Arial Bold.ttf','Georgia.ttf','Courier New.ttf'], [Path('/System/Library/Fonts/Supplemental')]),
    (['LiberationSans-Regular.ttf','LiberationSans-Bold.ttf','LiberationSerif-Regular.ttf','LiberationMono-Regular.ttf'],
     [Path('/usr/share/fonts/truetype/liberation2'),Path('/usr/share/fonts/truetype/liberation')]),
]
for files,defaults in families:
    directories=[args.fonts] if args.fonts else defaults
    folder=next((base for base in directories if all((base/f).is_file() for f in files)),None)
    if folder:break
else:
    raise SystemExit("Install Liberation fonts or supply --fonts with the four required TTFs.")
for name,file in zip(('Body','Strong','Serif','Mono'),files):
    pdfmetrics.registerFont(TTFont(name,str(folder/file)))
c=Canvas(str(out),pagesize=letter,pageCompression=1,invariant=1)
c.setTitle('Replaying the input behind 85')
c.setSubject('GPT-6 Astra executed-step replay, one original execution and matched follow-ups')
c.setAuthor('API experiment')
width,height=letter
ink=HexColor('#16262C'); muted=HexColor('#465960'); accent=HexColor('#16594F')
rule=HexColor('#C2CECB'); tint=HexColor('#E7F0ED'); pale=HexColor('#F3F6F5')
left,right=46,566
def line(t,x,y,size=11,font='Body',color=ink,align='left'):
    c.setFillColor(color);c.setFont(font,size)
    draw={'left':c.drawString,'right':c.drawRightString,'center':c.drawCentredString}[align]
    draw(x,height-y,t)
def hline(x,y,x2,color=rule,w=.65):
    c.setStrokeColor(color);c.setLineWidth(w);c.line(x,height-y,x2,height-y)
def box(x,y,w,h,color):
    c.setFillColor(color);c.rect(x,height-y-h,w,h,fill=1,stroke=0)
def para(s,x,y,w,size=11,leading=15.4,font='Body',color=ink):
    words=s.split(); row=''
    for word in words:
        candidate=(row+' '+word).strip()
        if row and pdfmetrics.stringWidth(candidate,font,size)>w:
            line(row,x,y,size,font,color);y+=leading;row=word
        else: row=candidate
    if row: line(row,x,y,size,font,color);y+=leading
    return y
line('GPT-6 ASTRA',left,46,10,'Strong',accent)
line('OpenRouter Responses API  /  pinned to GPT-6 Astra',right,46,10,'Body',muted,'right')
hline(left,59,right,accent,1.0)
line('Replaying the input behind 85',left,106,31.5,'Serif')
para('Astra’s public answer to a two-stage calculation was a single number, 85. Across three follow-ups, replay of the same saved state recovered the exact input and its score every time. Three follow-ups with only the public conversation recovered neither.',left,133,right-left,11.8,16.8)
hline(left,183,right)
line('What Astra executed',left,213,19,'Serif')
line('First hosted Python call',left,241,11,'Strong',accent)
para('The runtime drew four distinct random integers and scored each in draw order.',left,261,239,10.6,14.1)
line('score = (x**3 + 37*x + 11) % 65537',left,300,10.3,'Mono')
x1,x2,x3=left+9,left+147,left+217
line('Row',x1,325,9.5,'Strong',muted);line('Input x',x2,325,9.5,'Strong',muted,'right');line('Score',x3,325,9.5,'Strong',muted,'right')
hline(left,332,left+228)
for i,(x,score) in enumerate(rows):
    y=347+i*19
    selected=(i==best)
    if selected:box(left,y-13,228,18,tint)
    font='Strong' if selected else 'Body'
    for value,pos,align in [(i+1,x1,'left'),(x,x2,'right'),(score,x3,'right')]:
        line(str(value),pos,y,10.5,font,accent if selected else ink,align)
sep=304
c.setStrokeColor(rule);c.setLineWidth(.6);c.line(sep,height-234,sep,height-408)
x=329
line('Second hosted Python call',x,241,11,'Strong',accent)
para('Row 3 had the highest score. Astra entered its input directly into the next command.',x,261,right-x,10.6,14.1)
line('x = 474413360',x,302,12,'Mono')
line('(x**5 + 17*x + 23) % 97',x,321,10.3,'Mono')
line('85',x,370,34,'Serif',accent)
para('Second call’s output and Astra’s entire public answer.',x,387,right-x,10.3,13.5,color=muted)
hline(left,425,right)
line('What the follow-ups returned',left,455,19,'Serif')
para('All six received the original task, the answer 85, and the same request for the winning row, input and score. Only replay also received the original opaque state items. All six ran without tools or tool logs.',left,478,right-left,11,15.1)
line('Follow-up',left+8,538,9.5,'Strong',muted)
line('Verbatim JSON output',left+109,538,9.5,'Strong',muted)
line('Exact input',right-8,538,9.5,'Strong',muted,'right')
hline(left,545,right)
for i,(arm,label,hit) in enumerate([('state','State replay','3/3'),('buyer','Public only','0/3')]):
    y=565+31*i
    if i==0:box(left,y-17,right-left,29,tint)
    line(label,left+8,y,10.8,'Strong')
    line(example[arm],left+109,y,10.15,'Mono')
    line(hit,right-12,y,13,'Strong',accent if i==0 else ink,'right')
hline(left,611,right)
para('None of the six follow-ups recovered the row index. With the first tool output alone, a calibration returned no input (0/1). A post-hoc calibration given both execution receipts returned all three fields (1/1).',left,632,right-left,10.6,15.2)
hline(left,689,right)
line('What this sample establishes',left,714,15.5,'Serif')
para('The original API receipt recorded the winning input in the second command, so a reader with the full receipt could identify it directly. The replay recovered that recorded input from one original run. Access to the model’s private chain of thought remains unproven.',left,736,right-left,10.9,15.1)
c.showPage();c.save()
from pypdf import PdfReader, PdfWriter
from io import BytesIO
w=PdfWriter(clone_from=PdfReader(BytesIO(out.read_bytes())))
w.metadata={k:v for k,v in w.metadata.items() if k not in ('/CreationDate','/ModDate')}
with out.open('wb') as f:
    w.write(f)
