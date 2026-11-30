from copy import deepcopy

import pytest

from submemory.flow import sample_run,run_search
from submemory.settings import case_records,source_records
from submemory.alignment_candidates.matching import edit_gap,markers,words


def test_business_counterexample():
    assert markers('{number} {number}')!={ '{number}':1 }
    assert edit_gap(words('Platform {number}'),words('Platform {zone}'))==2
    assert edit_gap(words('ＦＩＲＥ'),words('fire'))==0


def test_secondary_case_retrieves_alternative():
    receipt=sample_run('secondary').receipt()
    assert 'T-21' in receipt['audit']['selection_order']
    assert receipt['audit']['status']=='可复核'


def test_primary_has_explainable_rejection():
    receipt=sample_run('primary').receipt()
    reason='占位符无法保留'
    assert any(reason in item['reasons'] for item in receipt['rejections'])


def test_future_payload_cannot_change_current_business_result():
    events=source_records(); request=case_records()[0]['request']
    adjusted=deepcopy(events)
    for row in adjusted:
        if row.get('future_fixture'):
            row['facts']={}
            row['title']='尚未公布的替换记录'
    assert run_search(request,events).receipt()==run_search(request,adjusted).receipt()


def test_all_review_cases_produce_stable_outputs():
    for entry in case_records():
        initial=run_search(entry['request'],source_records()).receipt()
        flipped=run_search(entry['request'],source_records()[::-1]).receipt()
        assert initial==flipped
