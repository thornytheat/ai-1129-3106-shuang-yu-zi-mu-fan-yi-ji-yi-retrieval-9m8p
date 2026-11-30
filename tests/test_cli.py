import json

from submemory.cli import main


def test_cli_json_success(capsys):
    assert main(['search','primary'])==0
    result=json.loads(capsys.readouterr().out)
    assert result['results']
    assert 'T-19' in result['audit']['selection_order']


def test_cli_unknown_case_is_an_error(capsys):
    assert main(['search','absent'])==2
    captured=capsys.readouterr()
    assert json.loads(captured.err)['code']=='OPERATION_FAILED'
    assert captured.out==''


def test_cli_evaluate(capsys):
    assert main(['evaluate','--cutoff','3'])==0
    result=json.loads(capsys.readouterr().out)
    assert result['cutoff']==3
    assert result['judged']==2


def test_cli_retire_lists_and_verifies_trial(capsys):
    assert main(['retire','--quota','5'])==0
    result=json.loads(capsys.readouterr().out)
    assert result['summary']['planned']==5
    assert len(result['retirement_list'])==5
    served={h['case'] for h in result['baseline_hits'] if h['served']}
    assert all(h['served'] for h in result['trial_hits'] if h['case'] in served)
    assert 'plan_stamp' in result and result['plan_stamp']


def test_cli_retire_rejects_bad_quota(capsys):
    assert main(['retire','--quota','0'])==2
    assert json.loads(capsys.readouterr().err)['code']=='OPERATION_FAILED'


def test_cli_custom_request_does_not_mutate_samples(capsys,tmp_path):
    import submemory.settings as settings
    payload=settings.case_records()[0]['request']; payload['top_k']=1
    path=tmp_path/'request.json'
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    assert main(['inspect',str(path)])==0
    result=json.loads(capsys.readouterr().out)
    assert len(result['results'])==1
    assert settings.case_records()[0]['request']['top_k']>1
