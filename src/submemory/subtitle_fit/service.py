from collections import Counter
from dataclasses import replace
from math import isfinite
from .contracts import ReuseOption,Selection
from .scoring import utility,postprocess

BUSINESS_MIX=0.87
REPEAT_COST=0.015


def eligible_options(eligibility,brief):
    for memory in eligibility.admitted:
        evidence=memory.evidence.copy()
        value,calc=utility(memory.business_row,brief,evidence)
        if not isfinite(value) or value<0 or value>1+1e-10:
            raise ValueError(f'无效可比得分 {memory.key}')
        confidence=value*BUSINESS_MIX+memory.relevance*(1-BUSINESS_MIX)
        evidence.update(calc)
        yield ReuseOption(memory.key,memory.title,memory.group,memory.revision,confidence,memory.relevance,value,evidence)


def interleave(options):
    waiting=dict((option.key,option) for option in options)
    seen=Counter()
    while waiting:
        rates={ref:memory.score-REPEAT_COST*min(seen[memory.group],2) for ref,memory in waiting.items()}
        ref=min(rates,key=lambda key:(-rates[key],-waiting[key].utility,key))
        choice=waiting.pop(ref)
        info=choice.evidence|{'same_source_before':seen[choice.group]}
        yield replace(choice,score=max(0,rates[ref]),evidence=info)
        seen[choice.group]+=1


def select(brief,eligibility):
    full=tuple(interleave(eligible_options(eligibility,brief.subtitle_constraints)))
    chosen,overflow=full[:brief.top_k],full[brief.top_k:]
    return Selection(chosen,overflow,postprocess(chosen,brief.subtitle_constraints))


def text_baseline(eligibility,recall,cutoff):
    supported=frozenset(reuse_proposal.key for reuse_proposal in eligibility.admitted)
    indices=(key for key in recall.channels.get('text',()) if key in supported)
    from itertools import islice
    return list(islice(indices,cutoff))

TRADEOFF_FIELDS = (('review_confidence', 'review_acceptance'),
 ('visible_chars', 'visible_grapheme_count'))


def shortlist_tradeoffs(selection):
    cards=[]
    offering=selection.ordered
    for idea in offering:
        entry={'candidate':idea.key,'group':idea.group}
        for key, label in TRADEOFF_FIELDS:
            entry[label]=idea.evidence[key]
        entry['rank_score']=round(idea.score,6)
        entry['business_weight']=round(idea.utility,6)
        cards.append(entry)
    if not offering:
        return {'leading':None,'score_margin':None,'review_options':[]}
    lead,*remaining=offering
    margin=max(0,lead.score-remaining[0].score) if remaining else None
    return {'leading':lead.key,'score_margin':round(margin,6) if margin is not None else None,
            'review_options':cards,'fallback_sources':sorted({reuse_proposal.group for reuse_proposal in remaining if reuse_proposal.group!=lead.group})}
