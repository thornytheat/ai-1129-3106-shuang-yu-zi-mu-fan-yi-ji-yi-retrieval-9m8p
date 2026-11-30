from difflib import SequenceMatcher
from ..alignment_candidates.service import words


def utility(memory,request,context):
    approval=(memory['reviews']-memory['corrections']+2)/(memory['reviews']+4)
    usage=1000*context['visible_chars']/max(1,request['duration']*request['cps'])
    return .69*context['edit_similarity']+.24*approval+.07*(1-usage),{'review_confidence':approval,'display_usage':usage}


def postprocess(ranked, request):
    choices=[]
    source_tokens=words(request['source'])
    for memory in ranked:
        context=memory.evidence
        pairs=SequenceMatcher(a=source_tokens,b=words(context['matched_source']),autojunk=False).get_opcodes()
        changed=[{'requested':source_tokens[a:b],'memory':words(context['matched_source'])[c:d],'change':tag}
                 for tag,a,b,c,d in pairs if tag!='equal']
        possible=1000*context['visible_chars']<=request['cps']*request['duration']
        choices.append({'memory':memory.key,'changes':changed,'review_copy':context['translation'],'display_fits':possible})
    return {'exact_source_reuse':[entry['memory'] for entry in choices if not entry['changes']],
            'translation_comparison':choices,'language':request['language']}
