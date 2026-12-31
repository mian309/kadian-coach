"""One locked file or one failed hourly run must not disable all retention."""

import asyncio
from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from coach import app as app_module
from coach.app import create_app
from coach.storage import Upload, now


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        yield c


def identity(client):
    token = client.post('/api/auth/guest', json={'name': '同学'}).json()['token']
    return {'Authorization': 'Bearer ' + token}


def upload(client, headers):
    blob = BytesIO()
    Image.new('RGB', (64, 64), 'white').save(blob, 'PNG')
    response = client.post('/api/uploads', headers=headers, files={'file': ('x.png', blob.getvalue(), 'image/png')})
    assert response.is_success, response.text
    return response.json()['id']


def test_cleanup_keeps_only_the_file_it_could_not_remove(client, monkeypatch, caplog):
    headers = identity(client)
    locked_id, removed_id = upload(client, headers), upload(client, headers)
    with client.app.state.db() as db:
        rows = [db.get(Upload, upload_id) for upload_id in (locked_id, removed_id)]
        for row in rows:
            row.created_at = now() - timedelta(days=31)
        locked_path, removed_path = Path(rows[0].path), Path(rows[1].path)
        db.commit()

    original = Path.unlink

    def unlink(path, missing_ok=False):
        if path == locked_path:
            raise PermissionError('simulated lock')
        return original(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, 'unlink', unlink)
    with caplog.at_level('WARNING'):
        client.app.state.cleanup()

    with client.app.state.db() as db:
        assert db.get(Upload, locked_id) is not None
        assert db.get(Upload, removed_id) is None
    assert locked_path.exists() and not removed_path.exists()
    assert 'Cleanup kept Upload' in caplog.text


def test_periodic_maintenance_keeps_running_after_a_failure(caplog):
    async def scenario():
        calls = 0
        blocked = asyncio.Event()

        async def task():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError('temporary')
            await blocked.wait()

        worker = asyncio.create_task(app_module.periodic_maintenance(task, 0))
        try:
            for _ in range(100):
                if calls >= 2:
                    break
                await asyncio.sleep(0)
            assert calls >= 2
        finally:
            worker.cancel()
            with pytest.raises(asyncio.CancelledError):
                await worker

    with caplog.at_level('WARNING'):
        asyncio.run(scenario())
    assert 'Periodic maintenance failed: RuntimeError' in caplog.text
