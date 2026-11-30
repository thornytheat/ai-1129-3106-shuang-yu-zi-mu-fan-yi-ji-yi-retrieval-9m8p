from fastapi.testclient import TestClient

from submemory.api import app
from submemory.settings import case_records

client=TestClient(app)


def test_openapi_document_exposes_business_domains():
    routes=client.get('/openapi.json').json()['paths']
    assert {'/api/v1/segment_request', '/api/v1/memory_revision', '/api/v1/alignment_candidates', '/api/v1/placeholder_protection', '/api/v1/subtitle_fit', '/api/v1/reuse_journal'}<=routes.keys()
    assert client.get('/docs').status_code==200


def test_case_and_post_serve_same_receipt():
    sample=client.get('/api/v1/cases/primary/result')
    actual=client.post('/api/v1/search',json=case_records()[0]['request'])
    assert sample.status_code==actual.status_code==200
    assert sample.json()==actual.json()
    assert sample.json()['results']


def test_typed_error_is_http_422():
    payload=case_records()[0]['request'].copy(); payload['criteria']={}
    response=client.post('/api/v1/search',json=payload)
    assert response.status_code==422
    assert response.json()['code']=='REQUEST_INVALID'
    assert set(response.json()['fields'])=={'cps', 'duration', 'language', 'source', 'speaker'}


def test_unknown_case_returns_404():
    response=client.get('/api/v1/cases/unknown/result')
    assert response.status_code==404


def test_evaluate_keeps_empty_truth_count():
    response=client.get('/api/v1/evaluate?cutoff=2')
    assert response.status_code==200
    assert response.json()['cases']==3
    assert response.json()['empty_truth']==1


def test_retirement_endpoint_returns_safe_plan():
    response=client.get('/api/v1/retirement?quota=5')
    assert response.status_code==200
    body=response.json()
    assert body['summary']['planned']==5
    served={h['case'] for h in body['baseline_hits'] if h['served']}
    assert all(h['served'] for h in body['trial_hits'] if h['case'] in served)


def test_retirement_endpoint_validates_quota():
    assert client.get('/api/v1/retirement?quota=0').status_code==422
    assert client.get('/api/v1/retirement?quota=61').status_code==422
