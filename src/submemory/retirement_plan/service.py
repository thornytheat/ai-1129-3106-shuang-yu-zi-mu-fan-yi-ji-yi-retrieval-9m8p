"""译审样单回放的翻译记忆下架规划。

五条业务约束均在此处落实：

1. 输出可据此下架的清单（按标识聚合该记忆的全部版本）。
2. 尽量腾够指定条数（quota）；同一条译文是多张样单首选时标注重审，由系统取舍。
3. 整份清单试删后，原本能搜到合格译文的样单不得落空。
4. 试删一条记忆的新版时，其旧版同样被过滤，不会重新进入快照被搜到。
5. 同一台账与同一组样单重跑，清单与命中结果保持一致（确定性排序 + plan_stamp）。
"""
from collections import defaultdict
from hashlib import sha256
import json

from ..memory_revision.service import snapshot
from ..segment_request.parsing import instant
from .contracts import CaseHits, RetirementCandidate, RetirementItem, RetirementPlan


def _run_search(payload, events):
    # 直接走底层各阶段，避免与 flow 编排层产生循环导入。
    from ..segment_request.service import parse
    from ..alignment_candidates.service import retrieve
    from ..placeholder_protection.service import assess
    from ..subtitle_fit.service import select
    request = parse(payload)
    view = snapshot(events, request.as_of)
    recalled = retrieve(request, view)
    eligible = assess(request, view, recalled)
    selected = select(request, eligible)
    return request, view, recalled, eligible, selected

MAX_QUOTA = 60


def _payload(entry, cutoff):
    return {**entry['request'], 'top_k': cutoff}


def _hits_for_case(entry, events, cutoff):
    """对单张样单重跑完整管线，返回放行（合格）命中与快照信息。"""
    _, view, _, _, selected = _run_search(_payload(entry, cutoff), events)
    qualified = tuple(option.key for option in selected.ordered)
    return CaseHits(key=entry['key'], label=entry.get('label', entry['key']),
                    served=bool(qualified), hits=qualified,
                    snapshot_stamp=view.stamp,
                    isolated=tuple(item.key for item in view.isolated))


def trial_search(cases, events, removed_ids, cutoff=5):
    """按标识过滤掉该记忆的全部台账事件（含所有修订/旧版），再逐单回放。

    结果按样单编号排序，使命中结果与样单输入顺序解耦，保证重跑一致。
    """
    removed = frozenset(removed_ids)
    remaining = [event for event in events if event.get('id') not in removed]
    hits = (_hits_for_case(entry, remaining, cutoff) for entry in cases)
    return tuple(sorted(hits, key=lambda item: item.key))


def _version_index(events):
    """按标识聚合台账里出现过的全部版本，供清单标注下架覆盖的修订号。"""
    revisions = defaultdict(set)
    groups = defaultdict(set)
    titles = defaultdict(set)
    for event in events:
        identity = event.get('id')
        if not isinstance(identity, str):
            continue
        revisions[identity].add(event.get('revision'))
        if isinstance(event.get('group'), str):
            groups[identity].add(event['group'])
        if isinstance(event.get('title'), str):
            titles[identity].add(event['title'])
    return revisions, groups, titles


def _sorted_strings(values):
    return tuple(sorted(values))


def _classify(cases, baseline, events):
    revisions, groups, titles = _version_index(events)
    leaders = defaultdict(list)
    served = defaultdict(list)
    for hits in baseline:
        if not hits.served:
            continue
        for identity in hits.hits:
            served[identity].append(hits.key)
        leaders[hits.hits[0]].append(hits.key)
    candidates = {}
    for identity in revisions:
        leader_cases = tuple(sorted(leaders.get(identity, ())))
        served_cases = tuple(sorted(served.get(identity, ())))
        candidates[identity] = RetirementCandidate(
            key=identity,
            revisions=tuple(sorted(r for r in revisions[identity] if isinstance(r, int))),
            groups=_sorted_strings(groups[identity]),
            titles=_sorted_strings(titles[identity]),
            leader_of=leader_cases,
            served_cases=served_cases,
            needs_re_review=len(leader_cases) >= 2)
    return candidates


def _priority(candidate):
    """贪心顺序：未被任何在服样单使用 → 单一首选 → 多单共用首选（需重审）→ 仅作备选。

    共用首选虽需重审，但其位置有其他合格译文兜底时可由系统放行；纯备选是首选
    被腾退后的兜底，必须最后处理，否则兜底先删会让首选永远无法下架。
    同一档内按标识字典序，保证重跑结果与样单输入顺序无关。
    """
    if not candidate.used:
        tier = 0
    elif not candidate.leader_of:
        tier = 3
    elif not candidate.needs_re_review:
        tier = 1
    else:
        tier = 2
    return tier, candidate.key


def _still_served(required_served, hits_by_case):
    return all(hits_by_case[case].served for case in required_served)


def _plan_fingerprint(stamp, cutoff, quota, ordered_ids, trial_hits):
    record = sha256()
    for value in (stamp, str(cutoff), str(quota), json.dumps(ordered_ids, ensure_ascii=False),
                  json.dumps([hits.as_receipt() for hits in trial_hits], sort_keys=True,
                             ensure_ascii=False)):
        raw = value.encode('utf-8')
        record.update(len(raw).to_bytes(4, 'big'))
        record.update(raw)
    return record.hexdigest()[:16]


def build_plan(cases, events, quota, cutoff=5):
    if not isinstance(quota, int) or not 1 <= quota <= MAX_QUOTA:
        raise ValueError(f'下架条数应为 1 至 {MAX_QUOTA} 的整数')
    if len(cases) > 60 or not 1 <= cutoff <= 30:
        raise ValueError('回放最多 60 单，截位为 1 至 30')

    baseline = trial_search(cases, events, (), cutoff)
    baseline_stamps = {hits.snapshot_stamp for hits in baseline}
    if len(baseline_stamps) != 1:
        raise ValueError('各样单基线快照不一致，无法生成统一的下架清单')
    # 可见性以最早查询时点的并集快照为准：该时点可见的标识才允许进入下架清单，
    # 隔离行（冲突/脏数据/已下架）不在可下架范围。
    base_view = snapshot(events, _earliest_as_of(cases))
    baseline_stamp = base_view.stamp
    visible = {row.key for row in base_view.rows}
    required_served = frozenset(hits.key for hits in baseline if hits.served)

    candidates = _classify(cases, baseline, events)
    # 只有快照可见的记忆才允许进入下架清单；隔离行不在可下架范围。
    removable = [candidate for key, candidate in candidates.items() if key in visible]
    removable.sort(key=_priority)

    chosen = []
    blocked = []
    current = set()
    for candidate in removable:
        if len(chosen) >= quota:
            break
        probe = current | {candidate.key}
        probe_hits = {hits.key: hits for hits in trial_search(cases, events, probe, cutoff)}
        if _still_served(required_served, probe_hits):
            chosen.append(candidate)
            current.add(candidate.key)
        else:
            emptied = sorted(case for case in required_served if not probe_hits[case].served)
            blocked.append({'id': candidate.key, 'reason': '试删会使在服样单落空',
                            'would_empty_cases': emptied,
                            'needs_re_review': candidate.needs_re_review})

    # 整份清单一次性试删复核，避免逐条贪心与最终集合出现偏差。
    final_hits = trial_search(cases, events, current, cutoff)
    final_by_case = {hits.key: hits for hits in final_hits}
    if not _still_served(required_served, final_by_case):
        raise ValueError('下架清单未通过整清单试删守恒校验')

    chosen_ids = [candidate.key for candidate in chosen]
    chosen_set = set(chosen_ids)
    retained = sorted((candidate for key, candidate in candidates.items()
                       if key in visible and key not in chosen_set), key=_priority)
    skipped = sorted((candidate for entry in blocked
                      for candidate in [candidates[entry['id']]]), key=_priority)

    items = []
    for candidate in chosen:
        reasons = ['多单共用首选，需重审取舍'] if candidate.needs_re_review else []
        if not candidate.used:
            reasons.append('无在服样单使用的冗余记忆')
        elif not candidate.leader_of:
            reasons.append('仅为备选，下架不影响首选命中')
        else:
            reasons.append('下架后仍有其他合格译文兜底')
        items.append(RetirementItem(key=candidate.key, revisions=candidate.revisions,
                                    reasons=tuple(dict.fromkeys(reasons)),
                                    needs_re_review=candidate.needs_re_review,
                                    affected_cases=candidate.served_cases))

    plan_stamp = _plan_fingerprint(baseline_stamp, cutoff, quota, chosen_ids, final_hits)
    return RetirementPlan(quota=quota, cutoff=cutoff, baseline_stamp=baseline_stamp,
                          plan_stamp=plan_stamp, retired=tuple(items),
                          retained=tuple(retained), skipped=tuple(skipped),
                          baseline_hits=baseline, trial_hits=final_hits,
                          blocked=tuple(blocked))


def _earliest_as_of(cases):
    return min(instant(entry['request']['as_of']) for entry in cases)
