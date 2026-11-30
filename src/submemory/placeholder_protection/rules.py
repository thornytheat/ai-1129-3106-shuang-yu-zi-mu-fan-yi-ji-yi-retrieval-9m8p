import re
import unicodedata
import re
import unicodedata
from ..alignment_candidates.service import markers


def screen(memory,request,context):
    visible=''.join('000' if part.startswith('{') else part for part in re.split(r'(\{\w+\})',memory['translation']))
    letters=sum(not (symbol.isspace() or unicodedata.category(symbol).startswith('P')) for symbol in visible)
    context.update(visible_chars=letters,translation=memory['translation'])
    return [reason for invalid,reason in ((memory['status']!='approved','译文未签核'),(memory['locale']!=request['language'],'语言区域不符'),
             (memory['style']!=request['speaker'],'说话方式不符'),(markers(request['source'])!=markers(memory['translation']) or markers(memory['source'])!=markers(memory['translation']),'占位符无法保留'),
             (context['edit_similarity']<.58,'原句距离过远'),(1000*letters>request['duration']*request['cps'],'屏显速度超限')) if invalid]


def collection_requirements(memory, subtitle_constraints, context):
    return {'missing_target_markers':sorted(set(context['source_markers'])-set(context['target_markers'])),
            'missing_display_ms':max(0,(1000*context['visible_chars']+max(1,subtitle_constraints['cps'])-1)//max(1,subtitle_constraints['cps'])-subtitle_constraints['duration']),
            'literal_checked':memory['locale']==subtitle_constraints['language'],'review_state':memory['status']}
