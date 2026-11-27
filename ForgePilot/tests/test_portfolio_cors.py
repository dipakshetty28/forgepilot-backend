from fastapi.testclient import TestClient
from app.main import app, settings


def test_portfolio_origin_explicit_only():
    client = TestClient(app)
    allowed = settings.portfolio_allowed_origins
    assert 'https://dipak-shetty-portfolio.vercel.app' in allowed
    r = client.options('/api/projects', headers={
        'Origin': 'https://dipak-shetty-portfolio.vercel.app',
        'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'X-App-Key'
    })
    assert r.status_code == 200
    assert r.headers['access-control-allow-origin'] == 'https://dipak-shetty-portfolio.vercel.app'
    r2 = client.options('/api/projects', headers={
        'Origin': 'https://untrusted.example',
        'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'X-App-Key'
    })
    assert 'access-control-allow-origin' not in r2.headers
