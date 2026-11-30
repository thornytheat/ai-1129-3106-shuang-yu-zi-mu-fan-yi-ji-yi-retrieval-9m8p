from collections import Counter
from .contracts import SubtitleDecision, Eligibility
from .rules import screen,collection_requirements


def verdict(brief,record,hit):
    facts=record.business_row()
    annotated=dict(hit.evidence)
    why=screen(facts,brief,annotated)
    payload={'key':record.key,'title':record.title,'revision':record.revision,'group':record.group,
             'relevance':hit.relevance,'business_row':facts,'evidence':annotated}
    if why:
        annotated['review_requirements']=collection_requirements(facts,brief,annotated)
    return SubtitleDecision(reasons=tuple(dict.fromkeys(why)),**payload)


def assess(ticket,view,candidates):
    source={event.key:event for event in view.rows}
    keys=[alignment.key for alignment in candidates.results]
    if len(set(keys))!=len(keys):
        raise ValueError('重复候选未能进入资格审查')
    external=set(keys)-source.keys()
    if external:
        raise ValueError('候选违反快照可见性')
    permitted=[]; omitted=[]
    for hit in candidates.results:
        subtitle_review=verdict(ticket.subtitle_constraints,source[hit.key],hit)
        (permitted if not subtitle_review.reasons else omitted).append(subtitle_review)
    return Eligibility(tuple(permitted),tuple(omitted))


def rejection_summary(evidence):
    invalid=evidence.rejected
    principal=Counter(memory.reasons[0] for memory in invalid)
    all_flags=Counter(reason for memory in invalid for reason in memory.reasons)
    scalar={'candidate_count':evidence.considered,'passed_count':len(evidence.admitted),'rejected_count':len(invalid)}
    return dict(scalar,first_cause=dict(principal),all_causes=dict(all_flags),multi_cause=sum(len(memory.reasons)>1 for memory in invalid))


def compatible_ids(evidence):
    return tuple(value.key for value in evidence.admitted)

REVIEW_DIMENSIONS = {'字幕发布': ['译文未签核', '语言区域不符', '说话方式不符', '屏显速度超限'], '译文完整性': ['占位符无法保留', '原句距离过远']}


def review_matrix(batch):
    groups={}
    dimensions={reason:dimension for dimension,reasons in REVIEW_DIMENSIONS.items() for reason in reasons}
    for outcome in batch.rejected:
        if not outcome.reasons:
            continue
        for reason in outcome.reasons:
            category=dimensions.get(reason,'需人工复核')
            record=groups.setdefault(category,{'records':set(),'reasons':set(),'critical':[]})
            record['records'].add(outcome.key)
            record['reasons'].add(reason)
            if reason==outcome.reasons[0]:
                record['critical'].append(outcome.key)
    return [{'domain':name,'candidate_ids':sorted(evidence['records']),'reasons':sorted(evidence['reasons']),
             'primary_count':len(evidence['critical']),
             'related_count':len(evidence['records']),
             'needs_joint_review':len(evidence['reasons'])>1,
             'all_records_blocked':len(evidence['critical'])==len(evidence['records']),
             'first_blocked_ids':sorted(evidence['critical'])} for name,evidence in sorted(groups.items())]
