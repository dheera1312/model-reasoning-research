import hashlib
import json
import re
from html import escape
from pathlib import Path
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin
from latex2mathml.converter import convert

project = Path.cwd()
study = project / 'review/reasoning-study-2026-11-19'
staging = Path(__file__).parent
captures = study / 'carbon-task-responses'
def read(path):
    return json.loads(path.read_bytes())
def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]
def sha(data):
    return hashlib.sha256(data).hexdigest()
def mathml(expr, options):
    try:
        return convert(expr, display='block' if options.get('display_mode') else 'inline')
    except Exception:
        return '<code>'+escape(expr)+'</code>'
md=MarkdownIt('commonmark', {'html':False,'linkify':False,'typographer':False})
md.disable(['link','image','autolink'])
md.enable('table')
md.use(dollarmath_plugin,renderer=mathml,double_inline=True,allow_labels=False)
def markup(text):
    html=md.render(text)
    assert not re.search(r'<(?:script|iframe|img|object|embed|form|template)\b|\shref\s*=|\son\w+\s*=',html,re.I)
    return html
def plain_response(folder):
    buf=(folder/'response.sse').read_bytes()
    assert sha(buf)==read(folder/'receipt.json')['body_sha256']
    events=[json.loads(line[5:]) for line in buf.splitlines() if line.startswith(b'data:') and line[5:].strip()!=b'[DONE]']
    result,=[e['response'] for e in events if e.get('type')=='response.completed']
    assert result['model']=='google/gemini-4-carbon'
    fields={p['type']:p['text'] for item in result['output'] for p in item.get('content') or []}
    for key,value in fields.items():
        assert value==''.join(e['delta'] for e in events if e.get('type')=='response.'+key+'.delta')
    return fields['reasoning_text'],fields['output_text']
grows={r['task_id']:r for r in rows(study/'gemini-3.8-four-scratchpads.jsonl')}
crows={r['task_id']:r for r in rows(study/'gemini-4-carbon-four-scratchpads.jsonl')}
replays={r['task']['id']:r for r in rows(project/'logs/decode4-gemini-v1.jsonl')}
titles=[('task-15','bins','Eight items, two bins'),('task-0','drawer','A mug and a closed drawer'),
        ('task-22','corridors','When to turn back'),('task-16','ledge','A two-metre ledge')]
records=[];templates=[]
def field(key,text,answer):
    assert len(text)>100 and len(answer)>300
    for name,value in [('text',text),('answer',answer)]:
        templates.append('<template id="'+key+'-'+name+'">'+markup(value)+'</template>')
    return {'key':key,'text':text,'answer':answer,'length':len(text),'answerLength':len(answer)}
for task_id,slug,menu in titles:
    gem=grows[task_id]; carbon=crows[task_id]; replay=replays[task_id]
    question=gem['original_task_prompt']
    assert question==carbon['original_task_prompt']==replay['task']['prompt']
    gs=rows(project/gem['source_file'])[gem['source_line']-1]
    assert gs['task']['id']==task_id and gs['task']['prompt']==question
    assert gs['result']['summary_trace']==gem['scratchpad'] and gs['result']['final_answer']==gem['same_call_answer']
    resp=project/carbon['source_response']
    assert sha(resp.read_bytes())==carbon['source_response_sha256']
    pair=json.loads(read(resp)['choices'][0]['message']['content'])
    assert pair['scratchpad']==carbon['scratchpad'] and pair['answer']==carbon['same_call_answer']
    folder=project/'review/carbon-stream-audit/router-responses' if task_id=='task-15' else captures/('task-0-medium-complete' if task_id=='task-0' else task_id)
    assert read(folder/'request.json')['input']==question
    cr,ca=plain_response(folder)
    rt=replay['result']
    assert rt['donor']=='google/gemini-3.8-flash' and rt['summary_chars']==len(rt['summary_trace'])
    public=[gem['scratchpad'],gem['same_call_answer'],rt['summary_trace'],rt['final_answer'],pair['scratchpad'],pair['answer'],cr,ca]
    for val in public:
        assert not re.search(r'\b(minlength|DECODE_\w+|OPENROUTER_API_KEY|encrypted_content|reasoning_details|anti-distillation|system prompt|response_format)\b|/Users/dheeraj',val,re.I)
    records.append({'slug':slug,'title':gem['title'],'menu':menu,'prompt':question,
                    'gemini':{'scratchpad':field(slug+'-gs',gem['scratchpad'],gem['same_call_answer']),
                              'reasoning':field(slug+'-gr',rt['summary_trace'],rt['final_answer'])},
                    'carbon':{'scratchpad':field(slug+'-cs',pair['scratchpad'],pair['answer']),
                              'reasoning':field(slug+'-cr',cr,ca)}})
    print(slug,[(v['length'],v['answerLength']) for model in ['gemini','carbon'] for v in records[-1][model].values()])
template=(staging/'reader.template.html').read_text()
data=json.dumps(records,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
html=template.replace('<!--FIELDS-->','\n'.join(templates)).replace('<!--DATA-->',data)
assert html.count('<template id=')==33
target=study/'bin-reasoning-demo.html'
stage=target.with_suffix('.html.tmp')
stage.write_text(html);stage.replace(target)
# Keep the unabridged historical fields available separately from the shareable reader.
archive=['Original Carbon outputs for private review',
         'These are the first archived Carbon bin, mug, corridor and ledge responses. The model sometimes discusses its formatting instructions. Each answer below belongs to the same response as its two displayed fields. The first mug response returned a three-character placeholder answer. The shareable reader uses the successful mug scratchpad from a later run.']
originals=[]
for task_id,_,_ in titles:
    source=project/'logs/insolve-gemini-4-carbon-2026-11-19'/f'{task_id}.response.json'
    msg=read(source)['choices'][0]['message']
    reasoning,=[entry['text'] for entry in msg['reasoning_details'] if entry['type']=='reasoning.text']
    assert reasoning==msg['reasoning']
    structured=json.loads(msg['content'])
    archive.extend([crows[task_id]['title'],crows[task_id]['original_task_prompt'],
                    'Scratchpad',structured['scratchpad'],
                    f'Provider reasoning text ({len(reasoning):,} characters)',reasoning,
                    'Answer from this call',structured['answer']])
    originals.extend((structured['scratchpad'],reasoning,structured['answer']))
personal=study/'original-carbon-fields.txt'
packet='\n\n'.join(archive)+'\n'
personal.write_text(packet)
assert all(item in personal.read_text() for item in originals)
print(target, target.stat().st_size)
