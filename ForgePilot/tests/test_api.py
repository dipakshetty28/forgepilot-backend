from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)


def test_health():
    r=client.get('/health')
    assert r.status_code==200
    assert r.json()['ok']


def test_frontend():
    r=client.get('/')
    assert r.status_code==200
    assert 'ForgePilot' in r.text


def test_config_does_not_leak_secrets():
    r=client.get('/api/config')
    assert r.status_code==200
    assert 'OPENAI_API_KEY' not in r.text
    assert r.json()['mode'] in ('demo','live')
    assert r.json()['github_integration'] == 'mcp'


def test_full_http_demo_lifecycle():
    payload={"title":"Handle division by zero gracefully","instruction":"Reject zero denominator with ValueError and preserve add behavior","repo":"demo/calculator","paths":["calculator.py"],"publish_pr":False}
    created=client.post('/api/jobs',json=payload)
    assert created.status_code==201
    body=created.json()
    assert body['status']=='awaiting_approval'
    assert 'denominator cannot be zero' in body['state']['audit']['diff']
    done=client.post(f"/api/jobs/{body['id']}/approval",json={'approved':True})
    assert done.status_code==200
    assert done.json()['status']=='completed'
    assert done.json()['state']['checks']['executed'] is False


def test_approval_rejected_when_not_waiting():
    assert client.post('/api/jobs/nonexistent/approval',json={'approved':True}).status_code==404
