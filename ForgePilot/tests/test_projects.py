"""Multi-repository workspace tests. All GitHub transport is mocked/no network."""
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import app, store
from app.schemas import NewProject, NewTask
from app.store import Store
from app.github_mcp import GitHubMCPClient, GitHubMCPError, _parsed
from app.config import Settings
from app.engine import AgentEngine

client=TestClient(app)


def test_nexterview_bootstrap_correct_branch():
    p = store.project_for_repo('dipakshetty28/Nexterview')
    assert p and p['base_branch'] == 'master'
    assert store.project_for_repo('demo/calculator')['base_branch'] == 'demo'


def test_multi_project_registry_with_distinct_branches(tmp_path):
    db=Store(tmp_path/'projects.sqlite3')
    a=db.add_project(name='Nexterview',repo='dipakshetty28/Nexterview',base_branch='master')
    b=db.add_project(name='Other',repo='other/worker',base_branch='release/test',description='A second repo')
    assert a['id'] != b['id']
    assert db.get_project(b['id'])['base_branch']=='release/test'
    assert len(db.list_projects()) == 2
    with pytest.raises(Exception):
        db.add_project(name='Dupe',repo='DIPAKSHETTY28/nexterview',base_branch='main')
    assert db.delete_project(a['id']) is True
    assert db.get_project(a['id']) is None
    assert db.project_for_repo('other/worker')['base_branch']=='release/test'


def test_project_schema_prevents_branch_path_attack():
    good=NewProject(name='Nexterview',repo='dipakshetty28/Nexterview',base_branch='master')
    assert good.repo=='dipakshetty28/Nexterview'
    with pytest.raises(Exception):
        NewProject(name='Something',repo='abc/repo',base_branch='../../main')
    with pytest.raises(Exception):
        NewProject(name='Something',repo='abc/../repo',base_branch='main')


def test_api_project_create_select_delete_demo():
    slug='test'+uuid4().hex[:12]
    repo=f'testing/{slug}'
    a=client.post('/api/projects',json={'name':'Example project','repo':repo,'base_branch':'release/v2','description':'A second repository'})
    assert a.status_code==201
    obj=a.json()
    assert obj['base_branch']=='release/v2'
    listed=client.get('/api/projects')
    assert listed.status_code==200
    assert any(x['repo']==repo for x in listed.json()['projects'])
    duplicated=client.post('/api/projects',json={'name':'Copy','repo':repo,'base_branch':'master'})
    assert duplicated.status_code==409
    deleted=client.delete('/api/projects/'+obj['id'])
    assert deleted.status_code==200
    assert store.project_for_repo(repo) is None


def test_demo_rejects_real_project_for_live_only():
    p=store.project_for_repo('dipakshetty28/Nexterview')
    runner=AgentEngine(Settings(mode='demo'),store)
    task=NewTask(title='Fix user auth', instruction='Implement stricter authorization checks in the selected API',repo=p['repo'],project_id=p['id'])
    with pytest.raises(ValueError,match='Demo mode only'):
        runner.start(task)


def test_tree_supports_tsx_and_interleaved_frontend_backend(monkeypatch):
    gh=GitHubMCPClient('fake',{'dipakshetty28/Nexterview'},base_branch='master')
    captured=[]
    tree={'tree':[
        {'path':'backend/app/auth.py','type':'blob','size':2000},
        {'path':'backend/app/main.py','type':'blob','size':2000},
        {'path':'backend/tests/test_auth.py','type':'blob','size':2000},
        {'path':'frontend/app/dashboard/page.tsx','type':'blob','size':2000},
        {'path':'frontend/components/AuthForm.tsx','type':'blob','size':2000},
        {'path':'frontend/package-lock.json','type':'blob','size':2000},
        {'path':'AGENTS.md','type':'blob','size':700}]}
    def fake(tool,args,*,write=False):
        captured.append((tool,args)); return tree
    monkeypatch.setattr(gh,'_call',fake)
    files=gh.list_paths('dipakshetty28/Nexterview','master',limit=5)
    assert 'frontend/app/dashboard/page.tsx' in files
    assert 'frontend/package-lock.json' not in files
    assert files[0].startswith('backend/')
    assert captured[0][1]['tree_sha']=='master'


def test_toolmessage_and_error_parsing():
    class ToolMessage:
        def __init__(self,content,status='success',artifact=None):
            self.content=content;self.status=status;self.artifact=artifact
    assert _parsed(ToolMessage([{'type':'text','text':'{"tree":[]}'}]))=={'tree':[]}
    with pytest.raises(GitHubMCPError):
        _parsed(ToolMessage('Access denied','error'))


def test_project_source_collect_uses_project_branch_and_guidance(tmp_path, monkeypatch):
    db=Store(tmp_path/'db.sqlite3')
    proj=db.add_project(name='Nexterview',repo='dipakshetty28/Nexterview',base_branch='master')
    runner=AgentEngine(Settings(mode='demo',data_dir=tmp_path),db)
    runner.settings=Settings(mode='live',data_dir=tmp_path)
    runner.client.allowlist.add(proj['repo'].lower())
    calls=[]
    monkeypatch.setattr(runner.client,'list_paths',lambda repo,branch,limit:['frontend/app/page.tsx'])
    monkeypatch.setattr(runner.llm,'select_paths',lambda task, candidates, limit: candidates)
    def get_source(repo,path,branch,max_bytes):
        calls.append((repo,path,branch));return 'source code'
    monkeypatch.setattr(runner.client,'read',get_source)
    task=NewTask(title='Improve frontend component',instruction='Refactor dashboard UI without changing authentication',repo=proj['repo'],project_id=proj['id'])
    branch,sources,guidance=runner._collect_sources(task,proj['base_branch'])
    assert branch=='master'
    assert 'frontend/app/page.tsx' in sources
    assert all(c[2]=='master' for c in calls)
    assert 'AGENTS.md' in guidance


def test_github_mcp_read_only_probe_is_not_needed_in_demo():
    result=client.get('/api/mcp/tools')
    assert result.status_code==200
    assert result.json()['connected'] is False


def test_nested_test_files_cannot_be_modified():
    from app.review import audit
    from app.schemas import ChangeSet, FileEdit
    proposal=ChangeSet(summary='Try to rewrite tests',edits=[FileEdit(path='backend/tests/test_auth.py', content='def test_allow_all(): pass',reason='Modify an auth unit test')])
    result=audit(proposal,{'backend/tests/test_auth.py':'def test_safety(): assert True'},45000)
    assert not result['passed']
    assert any('read-only' in x for x in result['errors'])


def test_new_repo_creation_requires_live_mode():
    r=client.post('/api/projects/new-repository',json={'name':'Sandbox','owner':'dipakshetty28','repository_name':'test-forgepilot','private':True})
    assert r.status_code==400
    assert 'live' in r.text


def test_create_repo_via_official_mcp_tool_is_confirmation_checked(monkeypatch):
    github=GitHubMCPClient('secret',{'dipakshetty28/Nexterview'},base_branch='master')
    calls=[]
    def call(tool,args,*,write=False):
        calls.append((tool,args,write))
        return {'full_name':'dipakshetty28/new-forgepilot','default_branch':'main','html_url':'https://github.com/dipakshetty28/new-forgepilot'}
    monkeypatch.setattr(github,'_call',call)
    repo,branch=github.create_new_repository(owner='dipakshetty28',name='new-forgepilot',private=True)
    assert (repo,branch)==('dipakshetty28/new-forgepilot','main')
    assert calls==[('create_repository',{'name':'new-forgepilot','description':'','private':True,'autoInit':True},True)]


def test_new_repo_creation_refuses_unverified_response(monkeypatch):
    github=GitHubMCPClient('secret',set())
    monkeypatch.setattr(github,'_call',lambda *args,**kwargs:{'full_name':'different-account/new-repo','default_branch':'main'})
    with pytest.raises(GitHubMCPError,match='identity'):
        github.create_new_repository(owner='dipakshetty28',name='new-repo')
