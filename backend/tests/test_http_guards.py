"""Response defaults and public health checks that keep browsers and local models safe."""

import pytest
from fastapi.testclient import TestClient

from coach import app as app_module
from coach.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        yield c


def test_browser_isolation_headers_cover_success_and_error_responses(client):
    for response in (client.get('/api/health'), client.get('/api/me')):
        assert response.headers['x-content-type-options'] == 'nosniff'
        assert response.headers['referrer-policy'] == 'same-origin'
        assert response.headers['x-frame-options'] == 'DENY'
        assert response.headers['content-security-policy'] == (
            "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
        )
        assert response.headers['permissions-policy'] == 'camera=(), microphone=(), geolocation=()'


def test_configured_cors_origins_ignore_spacing_and_trailing_slashes(tmp_path, monkeypatch):
    monkeypatch.setenv('CORS_ORIGINS', ' https://one.example/ , https://two.example , ')
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        for origin in ('https://one.example', 'https://two.example'):
            response = c.get('/api/health', headers={'Origin': origin})
            assert response.headers['access-control-allow-origin'] == origin
        assert 'access-control-allow-origin' not in c.get(
            '/api/health', headers={'Origin': 'https://other.example'}
        ).headers


def test_health_reuses_provider_readiness_within_a_short_window(tmp_path, monkeypatch):
    calls = []
    clock = [100.0]

    def probe():
        calls.append(1)
        return {
            'text_ocr_installed': False, 'formula_ocr_installed': False,
            'formula_ocr_isolated': False, 'text_ocr_loaded': False,
            'formula_ocr_loaded': False,
            'semantic': {'enabled': False, 'ready': False, 'model': 'qwen2.5:3b'},
        }

    monkeypatch.setattr(app_module, 'provider_status', probe)
    monkeypatch.setattr(app_module, 'monotonic', lambda: clock[0])
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        assert c.get('/api/health').is_success
        assert c.get('/api/health').is_success
        assert len(calls) == 1
        clock[0] += app_module.PROVIDER_STATUS_TTL + 1
        assert c.get('/api/health').is_success
        assert len(calls) == 2
