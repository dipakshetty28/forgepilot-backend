"""Network-free contract tests for GitHub MCP transport, policy and lifecycle."""
import base64
import pytest
from app.github_mcp import (GitHubMCPClient, GitHubMCPError, _file_text, _parsed,
                            _pr_url, validate_branch, validate_mcp_url)


def adapter():
    return GitHubMCPClient('fake-token', {'org/repo'}, base_branch='develop')


def test_read_and_write_mcp_connections_are_separated():
    gh=adapter()
    read=gh._connection(write=False)
    write=gh._connection(write=True)
    assert read['url'].endswith('/readonly')
    assert read['headers']['X-MCP-Readonly']=='true'
    assert 'push_files' not in read['headers']['X-MCP-Tools']
    assert 'create_branch' in write['headers']['X-MCP-Tools']
    assert write['url'].endswith('/mcp/')
    assert write['headers']['X-MCP-Readonly']=='false'
    assert 'Bearer fake-token'==write['headers']['Authorization']


def test_branch_and_server_validation():
    for b in ('../bad', '-branch', 'branch/', 'branch..bad', 'refs/heads/../../a', '', 'a b'):
        with pytest.raises(ValueError):validate_branch(b)
    assert validate_branch('feat/calc_fix-12')=='feat/calc_fix-12'
    with pytest.raises(ValueError):validate_mcp_url('http://evil.example/mcp/')
    with pytest.raises(ValueError):validate_mcp_url('https://example.com/mcp/')
    assert validate_mcp_url('https://api.githubcopilot.com/mcp/')=='https://api.githubcopilot.com/mcp/'


def test_tool_blocked_before_mcp_connection():
    gh=adapter()
    with pytest.raises(GitHubMCPError):gh._call('push_files',{'owner':'org'},write=False)
    with pytest.raises(GitHubMCPError):gh._call('delete_file',{'owner':'org'},write=True)


def test_file_response_variants():
    content='def add(x,y):\n    return x+y\n'
    b64=base64.b64encode(content.encode()).decode()
    assert _file_text({'encoding':'base64','content':b64},'src/a.py',45000)==content
    assert _file_text([{'type':'text','text':'Fetched content'}, {'type':'resource','resource':{'text':content}}],'src/a.py',45000)==content
    assert _file_text({'content':[{'type':'text','text':content}]},'src/a.py',45000)==content
    with pytest.raises(GitHubMCPError):_file_text({'type':'dir','entries':[]},'src',100)
    with pytest.raises(GitHubMCPError):_file_text(content,'src/a.py',5)
    with pytest.raises(GitHubMCPError):_parsed({'isError':True,'content':[{'text':'token unsafe output'}]})


def test_list_paths_calls_mcp_tree_with_requested_branch(monkeypatch):
    gh=adapter(); calls=[]
    def mock(tool,args,*,write=False):
        calls.append((tool,args,write))
        return {'tree':[{'path':'src/app.py','type':'blob','size':120},
                        {'path':'.env','type':'blob','size':200},
                        {'path':'docs/readme.md','type':'blob','size':100},
                        {'path':'a.bin','type':'blob','size':4}], 'truncated':False}
    monkeypatch.setattr(gh,'_call',mock)
    assert gh.default_branch('org/repo')=='develop'
    assert gh.list_paths('org/repo','develop')==['src/app.py','docs/readme.md']
    assert calls[0]==('get_repository_tree',{'owner':'org','repo':'repo','tree_sha':'develop','recursive':True},False)


def test_read_uses_mcp_not_github_rest(monkeypatch):
    gh=adapter(); calls=[]
    def mock(tool,args,*,write=False):
        calls.append((tool,args,write));return [{'type':'resource','resource':{'text':'hello'}}]
    monkeypatch.setattr(gh,'_call',mock)
    assert gh.read('org/repo','src/app.py','develop',50)=='hello'
    assert calls==[('get_file_contents',{'owner':'org','repo':'repo','path':'src/app.py','ref':'refs/heads/develop'},False)]


def test_stale_file_blocks_all_writes(monkeypatch):
    gh=adapter();calls=[]
    def mock(tool,args,*,write=False):
        calls.append(tool)
        return [{'type':'resource','resource':{'text':'changed on server'}}]
    monkeypatch.setattr(gh,'_call',mock)
    with pytest.raises(GitHubMCPError, match='Base branch changed'):
        gh.create_pull_request('org/repo','a'*32,'Fix', [{'path':'a.py','content':'new'}],
                               'develop',original_files={'a.py':'old'})
    assert calls==['get_file_contents']


def test_no_unreviewed_file_written(monkeypatch):
    gh=adapter();calls=[]
    monkeypatch.setattr(gh,'_call',lambda *args,**kwargs:calls.append(args))
    with pytest.raises(GitHubMCPError,match='reviewed existing files'):
        gh.create_pull_request('org/repo','a'*32,'Fix',[{'path':'new.py','content':'new'}],
                               'develop',original_files={'a.py':'old'})
    assert not calls


def test_partial_failure_is_visible_not_retried(monkeypatch):
    gh=adapter();calls=[]
    def mock(tool,args,*,write=False):
        calls.append(tool)
        if tool=='get_file_contents':return 'old'
        if tool=='push_files':raise GitHubMCPError('mock push failure')
        return {'ok':True}
    monkeypatch.setattr(gh,'_call',mock)
    with pytest.raises(GitHubMCPError,match='mock push failure'):
        gh.create_pull_request('org/repo','a'*32,'Fix',[{'path':'a.py','content':'new'}],
                               'develop',original_files={'a.py':'old'})
    assert calls==['get_file_contents','create_branch','push_files']


def test_pr_url_parsing():
    assert _pr_url({'html_url':'https://github.com/org/repo/pull/18'},'org/repo').endswith('/pull/18')
    assert _pr_url('Pull request created: https://github.com/org/repo/pull/16','org/repo').endswith('/pull/16')
    with pytest.raises(GitHubMCPError):_pr_url({'message':'done'},'org/repo')


def test_actual_adapter_wiring_uses_mcp_client_not_httpx(monkeypatch):
    """Fake the upstream package while exercising the real SDK integration method."""
    import asyncio
    import sys
    import types
    seen = {}
    class FakeTool:
        name='get_file_contents'
        async def ainvoke(self, args):
            seen['tool_args']=args
            return [{'type':'resource','resource':{'text':'valid source'}}]
    class FakeMCP:
        def __init__(self, connections, handle_tool_errors=True):
            seen['connection']=connections['github']
            seen['error_policy']=handle_tool_errors
        async def get_tools(self):return [FakeTool()]
    root=types.ModuleType('langchain_mcp_adapters')
    module=types.ModuleType('langchain_mcp_adapters.client')
    module.MultiServerMCPClient=FakeMCP
    monkeypatch.setitem(sys.modules,'langchain_mcp_adapters',root)
    monkeypatch.setitem(sys.modules,'langchain_mcp_adapters.client',module)
    gh=adapter()
    r=asyncio.run(gh._invoke_async('get_file_contents',{'owner':'org','repo':'repo','path':'a.py'},write=False))
    assert r[0]['resource']['text']=='valid source'
    assert seen['error_policy'] is False
    assert seen['connection']['transport']=='http'
    assert seen['connection']['url'].endswith('/readonly')
    assert seen['tool_args']=={'owner':'org','repo':'repo','path':'a.py'}
