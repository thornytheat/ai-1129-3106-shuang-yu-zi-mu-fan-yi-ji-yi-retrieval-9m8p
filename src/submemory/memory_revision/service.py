from itertools import chain
from .mapping import materialize


def snapshot(events,moment):
    size=len(events) if isinstance(events,(list,tuple)) else -1
    if size<0 or size>5000:
        raise ValueError('仅支持最多 5000 条的 JSON 台账')
    result=materialize(events,moment)
    result.assert_unique()
    return result


def summary_entry(reuse_proposal):
    return {'id':reuse_proposal.key,'group':reuse_proposal.group,'published_at':reuse_proposal.published.isoformat(),'title':reuse_proposal.title,'revision':reuse_proposal.revision}


def snapshot_receipt(materialized):
    visible=list(map(summary_entry,materialized.rows))
    isolated=list(map(lambda reuse_proposal:dict(id=reuse_proposal.key,reason=reuse_proposal.reason),materialized.isolated))
    return {'visible':len(visible),'isolated':len(isolated),'records':visible,'issues':isolated,'stamp':materialized.stamp}


def reconcile_snapshots(first,second):
    start=dict(map(lambda reuse_proposal:(reuse_proposal.key,reuse_proposal),first.rows))
    end=dict(map(lambda reuse_proposal:(reuse_proposal.key,reuse_proposal),second.rows))
    removed=sorted(set(start)-set(end))
    added=sorted(set(end)-set(start))
    baseline=sorted(set(start).intersection(end))
    changed=[]; unchanged=[]
    for identity in baseline:
        destination=changed if start[identity]!=end[identity] else unchanged
        destination.append(identity)
    return dict(old_stamp=first.stamp,new_stamp=second.stamp,added=added,removed=removed,updated=changed,stable=unchanged)
