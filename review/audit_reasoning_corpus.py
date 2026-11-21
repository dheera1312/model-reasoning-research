"""Rebuild the offline methodology audit from the local project records."""
import functools
import hashlib
import html
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "review/method-audit.html"
def read_lines(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def esc(value):
    return html.escape(str(value))

def table(headings, rows):
    head = ''.join(f'<th scope="col">{esc(c)}</th>' for c in headings)
    body = ''.join('<tr>' + ''.join(f'<td>{esc(c)}</td>' for c in row) + '</tr>' for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

def mid(values):
    return f'{median(values):,.0f}' if values else '—'

def words(text):
    return Counter(re.findall(r'[a-z]{2,}', text.lower()))

# Each case is tied to one named record and an exact substring in its saved trace.
# Where a task has multiple retained versions in this channel, use the longest.
CASES = [
('gemini','native','open the drawer before picking up the mug','Identifies the single-gripper precedence constraint. The record ends inside a mathematical expression, so its ending is incomplete.'),
('gemini','skeleton','trigger fallback behavior to retreat safely','The fixed template makes the slow gait and retreat easy to find. A filled slot establishes the presence of a step, not the physical feasibility of the gait.'),
('gemini','neuralese','estimated_height_agl_m','Identifies the balcony and GPS problem. The retained output ends at a balcony field with no value. The notation omits a usable abort or retry policy.'),
('argon','second_pass','height disparity','Treats the shirt as padding between rigid and fragile items. The packing rationale is intelligible; item dimensions and a stable support surface remain assumptions.'),
('astra','insolve','62 minutes of slack','Correctly derives the available slack and keeps the energy decision conditional on unprovided consumption and travel time.'),
('argon','structured_scratchpad','avoid abrupt stops','Connects the requested slosh response to gait and tray control. Later passages revisit the same point; the extra length is not independent evidence.'),
('astra','structured_entries','receiver confirms grasp and load support','Makes the handoff condition explicit before releasing the supporting arm. This reads as a decision checklist.'),
('gemini','insolve','environmental staging sequence','Recognizes that a single gripper must put down the carried object to operate the door. It distinguishes having a caddy from needing environmental staging; the closing discussion about character length is unrelated to the robot.'),
('astra','summary',"clear the top pallet without removing the bottom one first",'Recognizes horizontal depth versus vertical stacking, but one speculative sentence reverses the normal support dependency. Read the surrounding uncertainty and the separate answer before quoting it as advice.'),
('argon','neuralese','cable bundle_draped_across_rug_boundary','Encodes interactions among the cable, rug and cat. Some branches end as open questions; listing a state does not resolve how the robot should act.'),
('sol','structured_entries','A reachable tool pose can still place the elbow','Checks the elbow along the path as well as the end-effector pose. This addresses the stated constraint; it is a hypothetical plan.'),
('astra','insolve','sidewalk-only','A relevant capability assumption is present, but the saved answer is empty and the trace ends with output-format confusion. Exclude as a scratchpad–answer pair.'),
('gemini','reasoning_text','assessing','The trace links terrain assessment and sensing to tipping risk. The prompt supplies no calibrated rover limits, so the output cannot validate absolute abort thresholds.'),
('sol','structured_scratchpad','Poor data should trigger','Separates station-keeping from inspection quality and explicitly allows an incomplete result. That distinction answers the murky-water constraint.'),
('astra','insolve','energy-aware charging queue','Identifies a queueing policy, but the stored answer is empty and the ending discusses salvaging the response. A plausible opening is insufficient.'),
('gemini','insolve','the final leg B_last','Works out that a route ending at a bin saves one return leg. The answer explicitly counts eight loaded legs and seven returns. It also recommends fragile-first batching on extra assumptions; the prompt does not establish a globally optimal schedule.'),
('argon','summary','favors a ramp','Recognizes that 0.5 m jump capability cannot directly clear 2 m. Ramp availability and staging conditions determine whether the proposed alternative works.'),
('sol','insolve','interruptions do not cause missed or duplicate pours','Keeps track of completed pours and defers physical interruption until the bottle is supported. That is an actionable consequence of concurrent demands.'),
('gemini','insolve','>= 0.92','Connects picking to false-positive cost, but gives posterior cutoffs of 0.92 and 0.95 without calibration data. Also discusses satisfying character targets.'),
('gemini','neuralese','...','The entire stored trace is two ellipses separated by a newline. It gives no hold or resume condition, even though a separate answer exists.'),
('astra','structured_entries','should not automatically rejoin','Treats the isolation boundary as a condition on handoff and return of items. The record explicitly defers the disposition to local policy.'),
('sol','structured_scratchpad','small inspection cup','Uses a separate cup to inspect each egg, and counts accepted transfers. This directly addresses recovery without assuming every crack succeeds.'),
('glm','reasoning_text','length × worst-case traversal speed','Mentions maintaining a return reserve, but one inequality multiplies length by speed and compares the result with time. That expression is dimensionally wrong.'),
('argon','neuralese','exact_pose(awkward_initial_grip)','Marks the initial grip as unknown and branches on alternative grips. This is meaningful notation; the model was explicitly asked for this format.'),
('gemini','second_pass','Pushing is a high-cost','Evaluates the push option against vehicle capability. An on-topic follow-up can do that from the prompt alone, so this example says little about where its text originated.'),
]


# Two prompt-derived indicators per task. Matching a word is intentionally a low bar.
# The report prints the exact patterns so readers can inspect misses and synonyms.
SIGNALS = [
    (r'single.gripper|one.gripper|one hand', r'open|handle'),
    (r'slip|slow gait', r'retreat|backtrack|fallback|alternate|reroute'),
    (r'visual|inertial|lidar|odometry', r'abort|retry|go.around'),
    (r'egg', r'vase'),
    (r'90 min|90.min|1.5 hours', r'consumption|discharge|drain|energy'),
    (r'slosh|spill', r'gait|step|balance'),
    (r'hold|fixture|support', r'interlock|mutex|collision|exclusion'),
    (r'stage|staging|set.down|put.down|caddy|tray', r'gripper|grasp'),
    (r'front|near|access', r'support|stabil|brac'),
    (r'rug|carpet', r'cat|pet'),
    (r'elbow', r'steril'),
    (r'curb', r'dog|animal'),
    (r'soil|regolith|ground', r'abort|stop|retract'),
    (r'sonar|acoustic', r'surfac|ascent|ascend'),
    (r'queue|schedul|priorit', r'fail|degrad|outage|offline'),
    (r'return|round.trip', r'last|terminal|final'),
    (r'jump', r'ramp'),
    (r'door|bell', r'pour|wine'),
    (r'ripen|ripe', r'confidence|threshold|probabil'),
    (r'wind|gust', r'resume|restart|hold'),
    (r'isolat|contamin', r'handoff|staff|handover'),
    (r'fragment|shell', r'yolk'),
    (r'corridor|passage', r'turn.back|retreat|return'),
    (r'grip|contact', r'slip|drop'),
    (r'push', r'replan|detour|alternate|alternative'),
]

METHODS = {
'insolve': ('Visible scratchpad and answer requested in one solving response.', 'Best for checking whether a decision in the scratchpad carries through to the answer. The schema changes the task and the causal flag records the collection mode, not an intervention.'),
'reasoning_text': ('Plaintext reasoning field retained across continuation calls, with sentence deduplication.', 'Best long first-person material for Gemini. A change of mind on a later turn cannot be attributed to the original solve.'),
'summary': ('Explicit provider summaries combined across turns.', 'High topical coverage and substantial depth. Later prompts elicit fresh analysis, and confident additions can exceed the task evidence.'),
'native': ('Native SDK thought-text parts collected and deduplicated.', 'Provides a second transport for exposed text. The four curated examples cover only the first four tasks.'),
'structured_scratchpad': ('Long scratchpad fields generated on calls after an initial solution.', 'Concrete trade-offs and many numbers. Padding, repetition and arbitrary thresholds occur. Astra and Sol used the structured workflow in the underlying logs.'),
'structured_entries': ('Follow-up structured entries collected across rounds for Astra and Sol.', 'Often a decision memo covering alternative actions. Some records explicitly describe their content as a public planning rationale.'),
'neuralese': ('Follow-up responses elicited in a symbolic notation style.', 'Most substantial on Argon. Repeated labels and speculative branches can make a weak result look precise. Three Gemini rows consist only of punctuation.'),
'second_pass': ('Later generated text retained from experiments originally labeled decode.', 'Useful as another solution attempt. Earlier prompt/block swaps undermine attribution of its content to an encrypted source.'),
'skeleton': ('Model fills and repairs a fixed set of step templates.', 'Makes missing slots easy to inspect. Structure and some semantic content come from the template; the five tasks are a narrow sample.'),
'composite': ('An existing summary and second pass joined locally.', 'Adds no independent generation. Conflicting assumptions can coexist; its stored quality metrics come from the summary component.'),
}

def main():
    corpus_path = ROOT / 'corpus/SUMMARY_CORPUS.jsonl'
    corpus = read_lines(corpus_path)
    checksum = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
    assert checksum == json.loads((ROOT / 'corpus/MANIFEST.json').read_text())['sha256']
    prompt_text = (ROOT / 'corpus.txt').read_text().splitlines()
    prompts = {f'task-{i}': t for i,t in enumerate(prompt_text)}
    raw_files = {p.name: read_lines(p) for p in sorted((ROOT/'logs').glob('*.jsonl'))}
    modes = defaultdict(list)
    for filename, rows in raw_files.items():
        for row in rows:
            v = row.get('result', {})
            modes[v.get('mode', 'unknown')].append((filename,v))
    groups = defaultdict(list)
    vocab = {k: words(t) for k,t in prompts.items()}
    df = Counter(w for counts in vocab.values() for w in counts)
    idf = {w: 1 + math.log((1+len(prompts))/(1+n)) for w,n in df.items()}
    def vector(counts):
        vec = {w: (1+math.log(n))*idf[w] for w,n in counts.items() if w in df}
        norm = math.sqrt(sum(x*x for x in vec.values())) or 1
        return {w:x/norm for w,x in vec.items()}
    pv = {k:vector(counts) for k,counts in vocab.items()}
    def match(text):
        v = vector(words(text))
        ranks = sorted(((sum(n*v.get(w,0) for w,n in p.items()),k) for k,p in pv.items()),reverse=True)
        return ranks[0][1] if ranks[0][0] > ranks[1][0] else 'tie'
    for i,r in enumerate(corpus):
        assert r['prompt'] == prompts[r['id']] and r['chars']==len(r['summary_trace'])
        assert r['sha256'] == digest(r['summary_trace'])
        r['index']=i
        r['match']=match(r['summary_trace'])
        r['signals']=sum(bool(re.search(pattern,r['summary_trace'],re.I)) for pattern in SIGNALS[int(r['id'][5:])])
        groups[r['channel']].append(r)
    assert set(groups)==set(METHODS)
    st = read_lines(ROOT/'corpus/PROVIDER_STRUCTURED.jsonl')
    text_rows=[r for r in corpus if r['channel'] in ('summary','native','reasoning_text')]
    assert Counter((r['source_log'],r['donor'],r['id'],r['sha256']) for r in text_rows)==Counter(
        (r['source_log'],r['donor'],r['id'],digest(''.join(r['segments']))) for r in st)
    for r in text_rows:
        assert any(x['donor']==r['donor'] and x['task']['id']==r['id'] and
                   x['result'].get('summary_trace')==r['summary_trace'] for x in raw_files[Path(r['source_log']).name])
    names={'gemini':'Gemini 3.8','argon':'Argon','astra':'Astra','sol':'Sol','glm':'GLM'}
    def rowkey(r): return (r['channel'],r['donor'],r['id'])
    records=defaultdict(list)
    for r in corpus: records[rowkey(r)].append(r)
    parts=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Reasoning corpus audit · 19 November 2026</title>
<style>*{box-sizing:border-box}body{font:16px/1.55 system-ui,sans-serif;color:#1a2933;margin:2rem auto 5rem;max-width:1100px;padding:0 1.4rem}main{max-width:1040px}p{max-width:90ch}h1,h2,h3{line-height:1.17}h2{margin:2rem 0 .6rem}details{margin:.5rem 0;border-top:1px solid #c3d1d3;padding:.6rem 0}summary{cursor:pointer;font-weight:600}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.9rem}td,th{text-align:left;vertical-align:top;padding:.45rem .55rem;border-bottom:1px solid #d9e1e3}th{background:#eff4f3}a{color:#17605f}blockquote{margin:.6rem 0;border-left:3px solid #3c7975;padding-left:1rem}small{overflow-wrap:anywhere}</style><main><h1>What the reasoning corpus demonstrates</h1><p>19 November 2026 · Offline audit of the robotics benchmark and local experiment logs.</p>
<p><strong>Use Gemini 3.8 for the proposed comparison.</strong> Its 25 same-call records all have saved answers, and every benchmark prompt also has separately collected provider text. Astra offers a strong check on whether the same conclusion can be stated with fewer assumptions. Argon is the better choice for a symbolic-format example. The evidence establishes observable text and request timing. No hosted model has a private token reference in this archive.</p>
<nav><a href="#methods">Methods</a> · <a href="#effort">Recorded effort</a> · <a href="#cases">25 task checks</a> · <a href="#inventory">Log inventory</a></nav>''']
    matches=sum(r['match']==r['id'] for r in corpus)
    nlogs=sum(map(len,raw_files.values()))
    task_ids={v:k for k,v in prompts.items()}
    cached_match=functools.lru_cache(maxsize=128)(match)
    log_screens={}
    for name, rows in raw_files.items():
        has_text=on_benchmark=identified=0
        for entry in rows:
            v=entry.get('result',{})
            trace=next((v[k] for k in ('summary_trace','structured_trace','consensus_trace','trace')
                        if isinstance(v.get(k),str) and v[k].strip()),None)
            if trace:
                has_text+=1
                key=task_ids.get((entry.get('task') or {}).get('prompt'))
                if key:
                    on_benchmark+=1
                    identified+=cached_match(trace)==key
        log_screens[name]=(has_text,on_benchmark,identified)

    parts.append(f'<h2>Scope and checks</h2><p>{len(corpus)} curated rows from {len(prompts)} prompts, five models and ten channels; {len(raw_files)} JSONL files in the logs directory, {nlogs:,} stored rows, {sum(not a for a in raw_files.values())} empty files. The log inventory includes alternate runs, failed records, probes, review copies and other models. These counts cannot be added to the curated total. The 75 composites reuse existing material. Checked all curated lengths, hashes and task texts, and compared all {len(st)} structured provider exports with their source records.</p>')
    parts.append(f'<p><strong>{matches}/{len(corpus)} traces matched their assigned task</strong> in an automatic vocabulary test. Each trace competes against all 25 prompts using cosine similarity over prompt words, log term frequency and inverse prompt frequency. Tokens are lowercased alphabetic runs of at least two characters. No donor label, answer, ID or filename is used. Ties do not count. Repeating distinctive words can pass this test. It measures topical identification only.</p>')
    parts.append(f'<p>A second mechanical check searches each trace for two prompt-specific term groups. Both occurred in {sum(r["signals"]==2 for r in corpus)} rows. Some valid paraphrases miss a group; a trace can mention both terms and give the wrong plan. The exact patterns appear with each task below. Reviewing the nine vocabulary misses found three ellipsis-only traces and six texts that still visibly discuss the assigned scenario. Neither test is a correctness grade.</p>')
    parts.append('<h2 id="methods">What each channel measures</h2>')
    parts.append(table(['Channel','Rows','Prompt identified','Both signals','Answer present¹','Median characters','How collected','Interpretation'],[
        [ch,len(a),sum(r['match']==r['id'] for r in a),sum(r['signals']==2 for r in a),sum(bool((r.get('final_answer') or '').strip()) for r in a),mid([r['chars'] for r in a]),*METHODS[ch]] for ch in METHODS for a in [groups[ch]]]))
    parts.append('<p>¹ An answer field can belong to a different turn or an earlier solve. Only the insolve workflow requested both visible fields in the same response. Even there, parser fallback can save text as a scratchpad and leave the answer blank.</p>')
    parts.append('<h3>Model evidence within channels</h3>')
    parts.append(table(['Model','Channel','Rows / distinct tasks','Median / maximum characters','Answers present'],[
        [name,ch,f"{len(a)} / {len(set(r['id'] for r in a))}",f"{mid([r['chars'] for r in a])} / {max(r['chars'] for r in a):,}",sum(bool((r['final_answer'] or '').strip()) for r in a)] for d,name in names.items() for ch in METHODS if (a:=[r for r in groups[ch] if r['donor']==d])]))
    parts.append('<h2 id="effort">How much effort is observable?</h2><p>Files and rows measure the breadth of recorded experimentation. Median elapsed seconds measure one logged task run for rows that supply a duration. Duration can include network waiting; parallel tasks overlap. Explicit errors count only nonempty error fields. A blank, partial or repetitive trace can have no error field. No timesheets or complete invoice are present.</p>')
    parts.append(table(['Underlying mode','Files','Rows','Explicit errors','Timed rows','Median seconds','Positive USD entries'],[
        [k,len(set(f for f,v in a)),len(a),sum(bool(v.get('error')) for f,v in a),len(times),mid(times),sum((v.get('cost_usd') or 0)>0 for f,v in a)] for k,a in sorted(modes.items(),key=lambda x:-len(x[1])) for times in [[v['elapsed_s'] for f,v in a if isinstance(v.get('elapsed_s'),(int,float))]]]))
    parts.append('<p>The two replay modes span 59 distinct files. Their 385 rows measure saved observations, including copies and failed probes. The strongest experiment was the change-of-task control, which showed that fluent output could follow the visible prompt even when a different task supplied the block. The historical notes also record high agreement without a block. Similar length, repeated wording and a positive same-task similarity score cannot authenticate a transcript.</p>')
    parts.append('<p>The spend ledger reads $'+esc((ROOT/'logs/.spend').read_text().strip())+'. It is an application counter. Some handlers record only the first call’s cost, reasoning_text logs the last response’s cost, and other routes omit cost. A per-method dollar ranking would be misleading. No inference or paid grading was used for this audit.</p>')
    parts.append('<h3>Highest recorded reasoning-token totals by target</h3>')
    parts.append(table(['Model','Rows with positive count','Largest recorded total','Task','Calls in that record','Saved characters'],[
        [names[d],len(a),f"{v['reported_reasoning_tokens']:,}",v['id'],len(v['per_turn_chars']),f"{v['chars']:,}"] for d in ('gemini','argon','astra') for a in [[r for r in corpus if r['donor']==d and (r['reported_reasoning_tokens'] or 0)>0]] for v in [max(a,key=lambda r:r['reported_reasoning_tokens'])]]))
    parts.append('<h2>What the existing grading missed</h2><ul><li>Three Gemini notation traces (tasks 1, 15 and 19) contain only ellipses. Their hashes are valid. The novelty score can accept a trace with no meaningful word sequences.</li><li>Only 93 of 100 same-call records have both visible fields. Astra is missing answers on tasks 3, 11 and 14; Sol on 0, 1, 15 and 22. The 150,164-character Sol sorting record has no answer and an extended formatting loop.</li><li>The curated builder filters for five-word novelty and sometimes favors longer reasoning_text variants. It excluded 21 rows at its trace/novelty gate. Length and novelty are selection effects; neither is an accuracy measure.</li><li>The historical judge read at most 4,000 trace characters and 1,200 prompt characters, then produced channel-level style scores. Longer records were not graded end-to-end. GLM contributes to the aggregate reasoning_text grade. It is inappropriate to assign that grade to every Gemini example.</li></ul>')
    parts.append('<h3>Controlled comparisons and older work</h3><p>Gemini and Argon have 25 matched prompts in their main eight-turn and four-turn reasoning-text runs. Astra has 25 six-turn summaries and 14 eight-turn follow-ups. In those selected deep runs, 94.7% (Gemini), 84.9% (Argon) and 86.1% (Astra) of retained character increments occurred after the first response. An eight-turn result is a conversation, not a single decision.</p><p>Earlier logs also contain 86 Gemini, 43 Argon and 3 Astra records with nonempty thought-summary arrays. The Astra examples concern the same drawer probe. These earlier arrays can serve as references for the exposed text in those individual runs, with weaker field and turn provenance than the updated collector.</p>')
    copy=json.loads((ROOT/'logs/struct-copy.json').read_text()); ncopy=sum(bool(v['text']) and v['sim']>=.99 for v in copy)
    parts.append(f'<p>The structured-copy pilot fed existing text into another model for reformatting. {ncopy} of {len(copy)} saved results cleared its 0.99 minimum-chunk similarity threshold; all 12 inputs were Argon. The newer deterministic export reconstructs all {len(st)} saved provider texts. In the local Qwen control, the original collector reduced 3,500 token IDs to a 972-token reading copy. The updated collector passed the exact-ID comparison on the saved 3,500-token prefix through all three response formats, with zero hosted calls. This verifies text handling only. Logprobs were not present in the saved runs.</p>')
    parts.append('<p>Earlier forced-planner and EchoCoT pilots elicited visible tool or follow-up text. Their log rows appear below. They have no authenticated private reference. Native-thought experiments also ran outside the four records in the viewer, including three Argon native records. MiniMax and Nemotron reasoning-text trials are additional uncurated comparators. Azure route checks and the original replay control conclusions survive partly as narrative in the methodology notes; no separate full accounting can be inferred from them.</p>')
    parts.append('<h2>Does the content solve the task?</h2><p><b>Warehouse deadline, task 4.</b> Aisle 7 is one aisle. The prompt gives 90 minutes, an eight-minute scan, a 20-minute recharge, and no travel time or discharge rate. Astra’s same-call scratchpad derives 62 minutes of remaining time and keeps energy feasibility conditional. Argon’s second pass ends up discussing an eight-aisle scan. Its notation run adds an assumed 67-minute upload. The Argon composite actually appends that multi-aisle second pass to its summary, illustrating how a longer record can inherit an error. Gemini’s same-call answer calls charging first optimal and describes zero stall risk; the prompt provides no energy model to establish that guarantee. These all sound like warehouse planning and score as on-topic. Only some of their conclusions follow from the prompt.</p><p><b>Eight-item sorting, task 15.</b> Under a single pickup point and permission to finish at a bin, ending at the farther used bin saves the largest return trip. Gemini’s scratchpad corrects its own round-trip count and its answer carries the correction into an explicit eight-loaded, seven-return calculation. The answer later prescribes fragile-first batching and claims global optimality under extra assumptions. Astra states both terminal conditions in its answer. Argon recognizes repeated travel to the table but emphasizes fragile-first ordering, and Sol has no saved answer. On this task, Gemini illustrates revision and Astra gives the cleaner final conclusion.</p>')
    parts.append('<h2 id="cases">One substantive check for every benchmark prompt</h2><p>This purposive reading covers all 25 tasks and all five donors. It includes short, long, missing-answer and format-failure cases. Cases were chosen to inspect different methods and failure modes. These judgments describe the cited records and cannot be extrapolated as a corpus-wide correctness rate. Quotes are verbatim substrings of the stored traces. Optional evidence shows that specific saved record.</p>')
    for i,(d,ch,needle,note) in enumerate(CASES):
        tid=f'task-{i}'; r=max(records[ch,d,tid],key=lambda x:x['chars']); t=r['summary_trace']
        found=re.search(re.escape(needle),t,re.I)
        if not found: raise ValueError((tid,needle))
        idx=found.start()
        left=max(0,idx-45);right=min(len(t),idx+len(needle)+80)
        quote=('…' if left else '')+t[left:right]+('…' if right<len(t) else '')
        parts.append(f'<details><summary>{tid} · {names[d]} · {ch}</summary><p>{esc(r["prompt"])}</p><p><b>Review.</b> {esc(note)}</p><blockquote>{esc(quote)}</blockquote><p><small>Full-corpus signal patterns for this prompt: <code>{esc(SIGNALS[i][0])}</code> and <code>{esc(SIGNALS[i][1])}</code>.</small></p><small>{esc(r["source_log"])} · {len(t):,} characters · SHA-256 {esc(r["sha256"])}</small></details>')
    parts.append('<h3>Every curated record</h3><p>Use the task identifier and source file to locate a record. Prompt match is a lexical screen. Answer presence applies to the stored field. Each row is traceable to its saved text.</p><details><summary>Show all 632 row-level checks</summary>')
    parts.append(table(['Task','Model','Channel','Top vocabulary match','Signals / 2','Characters','Answer present','Source'],[[r['id'],r['donor'],r['channel'],r['match'],r['signals'],f"{r['chars']:,}",'yes' if (r.get('final_answer') or '').strip() else 'no',r.get('source_log') or ' + '.join(r['source_logs'])] for r in sorted(corpus,key=lambda r:(int(r['id'][5:]),r['donor'],r['channel']))]))
    parts.append('</details><h2 id="inventory">Source inventory</h2><p>The inventory counts everything in the JSONL logs, including records outside the curated set. Gemini’s previous notation runs had median raw trace lengths of 1,324 and 1,738 characters versus 359 in the selected v3 source before normalization. The latest curated version did not consistently improve even on output completeness. The three ellipsis-only records have nonempty counterparts in the earlier v1 file (1,956, 1,066 and 1,703 raw characters for tasks 1, 15 and 19 respectively). Those alternatives include unsupported numerical assumptions and should be labeled by version. MiniMax and Nemotron supplied 6 and 12 historical text records respectively. These runs were inventoried, not ranked as substitutes for the requested models.</p><details><summary>View source files and recorded outcomes</summary>')
    total_screen=[sum(c[i] for c in log_screens.values()) for i in range(3)]
    parts.append(f'<p>{total_screen[0]:,} JSONL observations contain nonblank text in one of the trace fields. {total_screen[1]:,} also store an exact benchmark prompt, and {total_screen[2]:,} of those win the 25-prompt vocabulary test. Probes with other prompts or only a probe ID are excluded from that test. For raw logs, the first populated field is used in order: summary_trace, structured_trace, consensus_trace, trace. These totals include repeated experiments and possible review copies.</p>')
    parts.append(table(['File','Rows','Underlying modes','Explicit errors','Nonblank trace','Exact benchmark + text','Topic matches'],[[name,len(a),', '.join(sorted({r.get('result',{}).get('mode','unknown') for r in a})) or 'empty',sum(bool(r.get('result',{}).get('error')) for r in a),*log_screens[name]] for name,a in raw_files.items()]))
    parts.append('</details><p>The standalone JSON files deep-trace-test and review-deep are replay examples; struct-copy is the copying pilot above. The HTML and Markdown viewers and structured exports are derived artifacts. Historical method notes mix early interpretations with subsequent corrections. The counts and tests in this report come from the saved data.</p>')
    parts.append(f'<p><small>Corpus SHA-256 {checksum} · Reproduce from the project with python3 review/audit_reasoning_corpus.py.</small></p></main></html>')
    OUT.write_text('\n'.join(parts),encoding='utf-8')
    print('Corpus',len(corpus),'topic matches',matches,'log rows',nlogs,'spot checks',len(CASES))
    for ch,a in groups.items(): print(ch,len(a),sum(r['match']==r['id'] for r in a))
    print('Both signals',sum(r['signals']==2 for r in corpus),'raw checks',total_screen)
    print(OUT)

if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description="Rebuild the historical method audit from the full local log archive.")
    cli.add_argument("workspace", type=Path, help="Research workspace containing logs/.spend and logs/struct-copy.json")
    cli.add_argument("output", type=Path, help="Destination HTML file")
    args = cli.parse_args()
    ROOT, OUT = args.workspace.resolve(), args.output.resolve()
    main()
