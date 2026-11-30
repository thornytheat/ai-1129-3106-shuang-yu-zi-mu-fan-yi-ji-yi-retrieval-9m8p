"""译审样单回放 · 翻译记忆下架清单的边界与守恒测试。"""
from copy import deepcopy

import pytest

from submemory.settings import case_records, source_records
from submemory.flow import retirement
from submemory.retirement_plan.service import build_plan, trial_search


def _event(identity, revision, translation, *, published='2026-11-20T08:00:00+08:00',
           effective_to=None, status='live', source='Stand clear of platform {number}.',
           locale='zh-CN', style='播报', review_state='approved', reviews=40, corrections=1,
           index_text='platform stand clear boarding announcement'):
    return {'id': identity, 'revision': revision, 'published_at': published,
            'effective_from': '2026-11-20T08:00:00+08:00', 'effective_to': effective_to,
            'status': status, 'title': f'{identity}-r{revision}', 'index_text': index_text,
            'group': '广播语料',
            'facts': {'source': source, 'translation': translation, 'locale': locale,
                      'style': style, 'status': review_state, 'reviews': reviews,
                      'corrections': corrections}}


def _case(key, source='Stand clear of platform {number}.', duration=2700):
    return {'key': key, 'label': key,
            'judgments': {},
            'request': {'text': 'boarding platform stand clear',
                        'as_of': '2026-11-29T11:00:00+08:00', 'top_k': 5,
                        'criteria': {'language': 'zh-CN', 'source': source,
                                     'speaker': '播报', 'duration': duration, 'cps': 8}}}


# ---- 要求 1：清单可据以按标识下架，且覆盖该标识的全部版本 --------------------

def test_plan_is_actionable_list_keyed_by_id_with_revisions():
    plan = build_plan(case_records(), source_records(), quota=3)
    receipt = plan.as_receipt()
    listed = receipt['retirement_list']
    assert listed, '应给出可下架清单'
    ids = [item['id'] for item in listed]
    assert len(ids) == len(set(ids)), '同一标识只能出现一次'
    assert all(item['revisions'] for item in listed)
    # T-19 在台账中含 rev1/rev2 两个版本，若被列入必须同时覆盖。
    t19 = next((item for item in listed if item['id'] == 'T-19'), None)
    if t19 is not None:
        assert t19['revisions'] == [1, 2]


# ---- 要求 2：尽量腾够配额；共用首选标注重审，系统取舍 -----------------------

def test_quota_is_met_when_safe_choices_exist():
    receipt = retirement(case_records(), source_records(), quota=5)
    assert receipt['summary']['planned'] == 5
    assert receipt['summary']['shortfall'] == 0


def test_shared_leader_is_flagged_for_re_review_and_system_decides():
    # 两张样单唯一合格译文都是 M-1：M-1 是共用首选，下架前必须重审。
    # M-2 原句完全不同，会被“原句距离过远”硬约束拦下，无法兜底。
    events = [_event('M-1', 1, '请与 {number} 号站台保持距离。'),
              _event('M-2', 1, '风暴预警 {number} 生效。',
                     source='Storm warning applies to platform {number}.',
                     index_text='storm warning platform service')]
    cases = [_case('a'), _case('b')]
    plan = build_plan(cases, events, quota=2)
    candidate = next(item for item in plan.retained if item.key == 'M-1')
    assert candidate.shared_leader and candidate.needs_re_review
    assert candidate.leader_of == ('a', 'b')
    # 系统取舍：M-1 一旦下架两张在服样单都会落空，因此被拦下；不相关的 M-2 可先腾退。
    assert [item.key for item in plan.retired] == ['M-2']
    assert plan.blocked[0]['id'] == 'M-1'
    assert plan.blocked[0]['would_empty_cases'] == ['a', 'b']
    receipt = plan.as_receipt()
    assert receipt['summary']['planned'] == 1
    assert receipt['summary']['shortfall'] == 1


def test_shared_leader_can_be_retired_when_fallback_keeps_every_case_served():
    # M-1 为两张样单首选，但 M-3 同样合格可兜底；重审后系统允许下架 M-1。
    events = [_event('M-1', 1, '请与 {number} 号站台保持距离。', reviews=60, corrections=0),
              _event('M-3', 1, '请与 {number} 号站台保持距离。', reviews=20, corrections=0)]
    cases = [_case('a'), _case('b')]
    plan = build_plan(cases, events, quota=1)
    m1 = next((item for item in plan.retired if item.key == 'M-1'), None)
    assert m1 is not None and m1.needs_re_review is True
    hits = {hits.key: hits for hits in plan.trial_hits}
    assert all(hits[name].served for name in ('a', 'b'))
    # M-1 下架后由 M-3 顶上首选，样单仍有合格译文。
    assert all(hits[name].hits == ('M-3',) for name in ('a', 'b'))


# ---- 要求 3：整清单试删后，原本有合格译文的样单不得落空 ----------------------

def test_full_list_trial_never_empties_a_served_case():
    for quota in (1, 3, 5, 8):
        receipt = retirement(case_records(), source_records(), quota=quota)
        base_served = {h['case'] for h in receipt['baseline_hits'] if h['served']}
        after = {h['case']: h for h in receipt['trial_hits']}
        for case in base_served:
            assert after[case]['served'] is True
        # 原本就无合格译文的样单不构成保护对象。
        assert all(after[h['case']]['served'] == h['served']
                   for h in receipt['baseline_hits'])


def test_removal_that_would_empty_case_is_recorded_as_blocked():
    receipt = retirement(case_records(), source_records(), quota=8)
    blocked = {item['id']: item for item in receipt['blocked_removals']}
    assert 'T-21' in blocked  # secondary 唯一合格译文
    assert 'secondary' in blocked['T-21']['would_empty_cases']
    assert receipt['summary']['shortfall'] >= 1


# ---- 要求 4：试删新版时旧版不会重新被搜到（按标识整链过滤） ------------------

def test_trial_removal_filters_every_revision_not_just_latest():
    events = [_event('R-1', 1, '旧版译文 {number}。', published='2026-11-20T08:00:00+08:00'),
              _event('R-1', 2, '新版译文 {number}。', published='2026-11-22T08:00:00+08:00'),
              _event('R-2', 1, '兜底译文 {number}。', reviews=10, corrections=0)]
    cases = [_case('only')]
    baseline = {h.key: h for h in trial_search(cases, events, ())}
    assert baseline['only'].hits[0] == 'R-1'  # 快照取修订号最大的新版
    removed = {h.key: h for h in trial_search(cases, events, ('R-1',))}
    assert 'R-1' not in removed['only'].hits
    assert all('R-1' not in hits.hits for hits in trial_search(cases, events, ('R-1',)))
    # 旧版没有借新版下架而复活；只剩 R-2 兜底，样单仍不落空。
    assert removed['only'].served and removed['only'].hits == ('R-2',)


def test_trial_snapshot_excludes_all_versions_of_removed_id():
    events = source_records()
    hits = trial_search(case_records(), events, ('T-19',))
    for entry in hits:
        assert 'T-19' not in entry.hits
    # 试删后快照戳应与基线不同，证明重建的快照里整链已消失。
    baseline_stamp = trial_search(case_records(), events, ())[0].snapshot_stamp
    assert hits[0].snapshot_stamp != baseline_stamp


# ---- 要求 5：同台账同样单重跑，清单与命中保持一致 ----------------------------

def test_plan_is_deterministic_across_runs_and_input_order():
    events = source_records()
    cases = case_records()
    first = retirement(cases, events, quota=6)
    second = retirement(deepcopy(cases), deepcopy(events), quota=6)
    assert first == second
    reversed_cases = retirement(cases[::-1], events[::-1], quota=6)
    assert reversed_cases['retirement_list'] == first['retirement_list']
    order = lambda rows: sorted(rows, key=lambda row: row['case'])
    assert order(reversed_cases['trial_hits']) == order(first['trial_hits'])
    assert reversed_cases['plan_stamp'] == first['plan_stamp']


def test_plan_stamp_changes_when_inputs_change():
    base = build_plan(case_records(), source_records(), quota=4)
    other = build_plan(case_records(), source_records(), quota=5)
    assert base.plan_stamp != other.plan_stamp


# ---- 入参校验与隔离行不进入下架范围 ------------------------------------------

def test_invalid_quota_rejected():
    with pytest.raises(ValueError):
        build_plan(case_records(), source_records(), quota=0)
    with pytest.raises(ValueError):
        build_plan(case_records(), source_records(), quota=61)


def test_isolated_rows_are_never_offered_for_retirement():
    plan = build_plan(case_records(), source_records(), quota=8)
    all_listed = {item['id'] for item in plan.as_receipt()['retirement_list']}
    retained = {item.key for item in plan.retained}
    assert not {'T-19-CONFLICT', 'T-19-REVIEW'} & (all_listed | retained)
