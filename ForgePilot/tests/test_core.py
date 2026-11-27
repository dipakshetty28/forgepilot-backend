import os
from pathlib import Path
from pydantic import ValidationError
import pytest
from app.schemas import NewTask, ChangeSet, FileEdit, validate_path
from app.review import audit
from app.sandbox import check_edits
from app.llm import DEMO_EDIT
from app.config import Settings
from app.store import Store
from app.engine import AgentEngine


def test_safe_path_guards():
    for value in ('../etc/passwd', '/root', '.env', '.github/workflows/ci.yml', 'src/../../a.py', 'foo\\bar.py', 'tools/publish.sh'):
        with pytest.raises(ValueError):
            validate_path(value)
    assert validate_path('src/calculator.py') == 'src/calculator.py'


def test_validate_task():
    NewTask(title='Fix calculator', instruction='Make zero denominator safe')
    with pytest.raises(ValidationError):
        NewTask(title='Short', instruction='bad')


def test_audit_delta():
    good = ChangeSet(summary='Fix a numerical issue', edits=[FileEdit(path='calculator.py', content='def divide(a,b):\n    return a/b\n',reason='Change divide behavior')])
    findings = audit(good,{'calculator.py':'def divide(a,b):\n    return None\n'},45000)
    assert findings['passed'] and '@@' in findings['diff']


def test_audit_rejects_new_files_and_dangerous_calls():
    proposal = ChangeSet(summary='Modify a test file safely', edits=[FileEdit(path='test.py', content='import os\nos.system("x")\n', reason='Test dangerous call')])
    results = audit(proposal, {'test.py':'print(1)\n'}, 45000)
    assert not results['passed']
    proposal2 = ChangeSet(summary='Add a file without authorization', edits=[FileEdit(path='unknown.py', content='print(1)\n',reason='New file request')])
    assert not audit(proposal2, {'known.py':'print(2)'}, 45000)['passed']


def test_demo_edits_are_syntactically_valid():
    from ast import parse
    parse(DEMO_EDIT.edits[0].content)


def test_sandbox_disabled_is_honest():
    result=check_edits([e.model_dump() for e in DEMO_EDIT.edits], {'calculator.py':'def divide(a,b):return a/b'},
                        Path('examples/sample_repo'),False,30)
    assert result['passed'] and not result['executed'] and 'NOT executed' in result['output']


def test_offline_demo_roundtrip(tmp_path,monkeypatch):
    import app.engine as e
    # Environment has no LangGraph dependency; fallback is explicit in that case.
    settings=Settings(mode='demo',data_dir=tmp_path,allow_docker=False)
    store=Store(tmp_path / 'jobs.sqlite3')
    runner=AgentEngine(settings,store)
    task=NewTask(title='Handle division by zero gracefully',instruction='Use ValueError for denominator zero and preserve arithmetic',repo='demo/calculator')
    job=runner.start(task)
    assert job['status']=='awaiting_approval'
    assert 'ValueError' in job['state']['audit']['diff']
    after=runner.resume(job['id'],True)
    assert after['status']=='completed'
    assert after['state']['checks']['passed']
    assert not after['state']['checks']['executed']


def test_demo_rejects_workflow(tmp_path):
    settings=Settings(mode='demo',data_dir=tmp_path,allow_docker=False)
    store=Store(tmp_path/'jobs.sqlite3')
    runner=AgentEngine(settings,store)
    task=NewTask(title='Handle division by zero gracefully',instruction='Use ValueError for denominator zero and preserve arithmetic')
    job=runner.start(task)
    rejected=runner.resume(job['id'],False)
    assert rejected['status']=='rejected'
    with pytest.raises(ValueError):
        runner.resume(job['id'],True)


def test_github_allowlist_no_side_effects():
    from app.github_mcp import GitHubMCPClient, GitHubMCPError
    client=GitHubMCPClient('secret',{'approved/repo'})
    with pytest.raises(GitHubMCPError):
        client.verify('not-approved/repo')


def test_real_function_call_file_selection_is_bounded(monkeypatch):
    from types import SimpleNamespace
    from app.llm import LLMAdapter
    agent=LLMAdapter(api_key='test',model='gpt-4o-mini',demo=False)
    call=SimpleNamespace(type='function_call',name='select_source_files',arguments='{"paths":["src/main.py"]}')
    fake=SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs:SimpleNamespace(output=[call])))
    monkeypatch.setattr(agent,'_client',lambda:fake)
    assert agent.select_paths('Change the calculation logic', ['src/main.py','src/other.py'],1)==['src/main.py']
    call.arguments='{"paths":["not-in-repo.py"]}'
    with pytest.raises(ValueError):
        agent.select_paths('Change the calculation logic',['src/main.py'],1)


def test_github_mcp_pr_uses_draft_after_expected_reads(monkeypatch):
    from app.github_mcp import GitHubMCPClient
    gh=GitHubMCPClient('token',{'org/repo'})
    calls=[]
    def invoke(tool,args,*,write=False):
        calls.append((tool,args,write))
        if tool=='get_file_contents':
            return [{'type':'resource','resource':{'text':'old content'}}]
        if tool=='create_pull_request':
            return {'html_url':'https://github.com/org/repo/pull/12'}
        return {'ok':True}
    monkeypatch.setattr(gh,'_call',invoke)
    url=gh.create_pull_request('org/repo','a'*32,'Fix division',
        [{'path':'calculator.py','content':'new content'}],'main',
        original_files={'calculator.py':'old content'})
    assert url=='https://github.com/org/repo/pull/12'
    assert [x[0] for x in calls]==['get_file_contents','create_branch','push_files','create_pull_request']
    assert [x[2] for x in calls]==[False,True,True,True]
    assert calls[-1][1]['draft'] is True
    assert calls[2][1]['files']==[{'path':'calculator.py','content':'new content'}]


def test_python_transport_model_converts_to_strict_schema():
    from app.llm import LLMPlan,LLMChangeSet
    from app.schemas import Plan,ChangeSet
    plan=LLMPlan(objective='Fix validation',steps=['Inspect','Edit'],validation=['Tests'],risks=['Compatibility'])
    assert Plan.model_validate(plan.model_dump()).steps[0]=='Inspect'
    edit=LLMChangeSet(summary='Edit a function',edits=[{'path':'a.py','content':'print(1)\n','reason':'Better behavior'}],tests_to_run=[])
    assert ChangeSet.model_validate(edit.model_dump()).edits[0].path=='a.py'
