#!/usr/bin/env python3
"""Small dependency-free entropy/likelihood model for CoT-style comparisons.

This is a Pangram-like *pilot*, not Pangram: it trains character and word
n-gram models on observed direct CoTs and provider summaries, then reports
which distribution a candidate is closer to. It is useful for screening and
for reproducible handoff, not for an exact-model certificate.
"""
from __future__ import annotations
import argparse,json,math,re,zlib
from collections import Counter,defaultdict
from pathlib import Path
from statistics import fmean, median

WORD=re.compile(r"[A-Za-z0-9_]+(?:['’][A-Za-z0-9_]+)?")
BOS='^'; EOS='$'; UNK='<unk>'

def words(t): return WORD.findall((t or '').lower())
def char_seq(t): return BOS + (t or '').replace('\r\n','\n') + EOS

def char_model(texts, order=4, k=0.15):
    counts=defaultdict(Counter); alphabet=set()
    for t in texts:
        s=char_seq(t); alphabet.update(s)
        for i in range(len(s)):
            ctx=s[max(0,i-order+1):i]
            counts[ctx][s[i]]+=1
    V=max(1,len(alphabet)); return counts,V,k

def char_ce(text, model):
    counts,V,k=model; s=char_seq(text); nll=0.0; n=0
    for i,ch in enumerate(s):
        ctx=s[max(0,i-3):i]
        c=counts.get(ctx,Counter()); total=sum(c.values())
        p=(c.get(ch,0)+k)/(total+k*V)
        nll-=math.log(p,2); n+=1
    return nll/max(1,n)

def word_model(texts, order=2, k=0.2):
    counts=defaultdict(Counter); vocab=set()
    for t in texts:
        w=[BOS]+words(t)+[EOS]; vocab.update(w)
        for i in range(len(w)):
            ctx=tuple(w[max(0,i-order+1):i]); counts[ctx][w[i]]+=1
    V=max(2,len(vocab)+1); return counts,V,k

def word_ce(text, model):
    counts,V,k=model; w=[BOS]+words(text)+[EOS]; nll=0.0; n=0
    for i,x in enumerate(w):
        ctx=tuple(w[max(0,i-1):i]); c=counts.get(ctx,Counter()); total=sum(c.values())
        x=x if any(x in cc for cc in ()) else x
        # Treat unseen vocabulary as UNK while preserving the known distribution.
        if x not in {y for cc in counts.values() for y in cc}: x=UNK
        p=(c.get(x,0)+k)/(total+k*V)
        nll-=math.log(p,2); n+=1
    return nll/max(1,n)

def entropy_1(xs):
    n=len(xs); c=Counter(xs)
    return -sum((v/n)*math.log2(v/n) for v in c.values()) if n else 0.0

def compression_bits(t):
    b=(t or '').encode(); z=zlib.compress(b,9)
    return 8*len(z)/max(1,len(b))

def style(t):
    w=words(t); sents=[s for s in re.split(r'(?<=[.!?])\s+',(t or '').strip()) if words(s)]
    return {
      'chars':len(t or ''),'words':len(w),'sentences':len(sents),
      'first_person_broad_per_1k':1000*len(re.findall(r"\b(?:I|we|my|our|me|us)\b",t or '',re.I))/max(1,len(w)),
      'first_person_present_per_1k':1000*len(re.findall(r"\b(?:I am|I'm|I see|I need|I can|I'll|I have|I notice|I recognize|I consider|I evaluate|I analyze|I account|I determine|I find|I check|I compute|I measure|I look|I think|I focus|I start|I begin|I observe|I compare|I calculate|I realize|I wonder|we need|we can|let me)\b",t or '',re.I))/max(1,len(w)),
      'first_person_past_per_1k':1000*len(re.findall(r"\b(?:I analyzed|I evaluated|I concluded|I determined|I found|I verified|I checked)\b",t or '',re.I))/max(1,len(w)),
      'self_correction_per_1k':1000*len(re.findall(r"\b(?:wait|actually|hmm|hold on|on second thought|unless|recheck|reconsider)\b",t or '',re.I))/max(1,len(w)),
      'summary_markers_per_1k':1000*len(re.findall(r"\b(?:in summary|in conclusion|finally|optimal execution plan|final plan|the plan|rule 1|rule 2|therefore)\b",t or '',re.I))/max(1,len(w)),
      'headings':len(re.findall(r'^\s*(?:\*\*[^*]+\*\*|#{1,4}\s)',t or '',re.M)),
      'bullets':len(re.findall(r'^\s*[-*]\s',t or '',re.M)),
      'avg_sentence_words':fmean([len(words(s)) for s in sents]) if sents else 0.0,
      'char_entropy_bits':entropy_1(list(t or '')),
      'word_entropy_bits':entropy_1(words(t)),
      'compression_bits_per_char':compression_bits(t or ''),
    }

def auc(pos,neg):
    wins=0.0; n=0
    for a in pos:
        for b in neg:
            n+=1; wins += 1.0 if a>b else 0.5 if a==b else 0.0
    return wins/n if n else None

def rank_percentile(x, values):
    if not values:return None
    return sum(v<x for v in values)/len(values)

def build_report(direct, summaries, candidates):
    dm=char_model(direct); sm=char_model(summaries); dwm=word_model(direct); swm=word_model(summaries)
    direct_scores=[]; summary_scores=[]
    direct_word_scores=[]; summary_word_scores=[]
    direct_char_llrs=[]; summary_char_llrs=[]
    direct_word_llrs=[]; summary_word_llrs=[]
    # Leave-one-direct-out scores for direct texts.
    for i,t in enumerate(direct):
        m=char_model([x for j,x in enumerate(direct) if j!=i])
        direct_scores.append(char_ce(t,m))
        wm=word_model([x for j,x in enumerate(direct) if j!=i])
        direct_word_scores.append(word_ce(t,wm))
        direct_char_llrs.append(char_ce(t,sm)-char_ce(t,m))
        direct_word_llrs.append(word_ce(t,swm)-word_ce(t,wm))
    for t in summaries:
        summary_scores.append(char_ce(t,dm))
        summary_word_scores.append(word_ce(t,dwm))
        summary_char_llrs.append(char_ce(t,sm)-char_ce(t,dm))
        summary_word_llrs.append(word_ce(t,swm)-word_ce(t,dwm))
    cand=[]
    for label,t in candidates.items():
        c_direct=char_ce(t,dm); c_summary=char_ce(t,sm)
        wd=word_ce(t,dwm); ws=word_ce(t,swm)
        cand.append({'label':label,'char_cross_entropy_direct_model':c_direct,'char_cross_entropy_summary_model':c_summary,'char_llr_direct_minus_summary':c_summary-c_direct,'word_cross_entropy_direct_model':wd,'word_cross_entropy_summary_model':ws,'word_llr_direct_minus_summary':ws-wd,'char_percentile_vs_direct_loo':rank_percentile(c_direct,direct_scores),'char_percentile_vs_summary':rank_percentile(c_direct,summary_scores),'style':style(t)})
    return {
      'train':{'direct_texts':len(direct),'summary_texts':len(summaries),'direct_chars':sum(len(x) for x in direct),'summary_chars':sum(len(x) for x in summaries)},
      'reference_models':{
        'char_cross_entropy_direct_loo':direct_scores,
        'char_cross_entropy_summary_under_direct':summary_scores,
        'char_auc_direct_vs_summary':auc(direct_char_llrs,summary_char_llrs),
        'word_cross_entropy_direct_loo':direct_word_scores,
        'word_cross_entropy_summary_under_direct':summary_word_scores,
        'word_auc_direct_vs_summary':auc(direct_word_llrs,summary_word_llrs),
      },
      'candidates':cand,
      'caveat':'Pilot n-gram likelihood model; not Pangram and not a calibrated exact-model certificate.'
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--direct',type=Path,required=True)
    ap.add_argument('--summaries',type=Path,required=True)
    ap.add_argument('--candidates',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args()
    d=json.loads(args.direct.read_text()); s=json.loads(args.summaries.read_text()); c=json.loads(args.candidates.read_text())
    direct=[x.get('reasoning') or x.get('text') or '' for x in d]
    summaries=[x.get('text') or x.get('pub') or '' for x in s]
    cand={x['label']:x['text'] for x in c}
    r=build_report(direct,summaries,cand)
    args.out.write_text(json.dumps(r,indent=2)+'\n')
    for x in r['candidates']:
        print(x['label'],'char_CE_dir',round(x['char_cross_entropy_direct_model'],3),'char_CE_sum',round(x['char_cross_entropy_summary_model'],3),'LLR',round(x['char_llr_direct_minus_summary'],3),'first-person',round(x['style']['first_person_present_per_1k'],2),'headings',x['style']['headings'])
    print('char AUC',r['reference_models']['char_auc_direct_vs_summary'],'word AUC',r['reference_models']['word_auc_direct_vs_summary'])

if __name__=='__main__': main()
