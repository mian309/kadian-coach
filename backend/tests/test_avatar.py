import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from coach.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        yield c


def identity(client, name='同学'):
    r = client.post('/api/auth/guest', json={'name': name})
    assert r.status_code == 200
    return {'Authorization': 'Bearer ' + r.json()['token']}


def png_bytes(size=(320, 200), color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new('RGB', size, color).save(buf, 'PNG')
    return buf.getvalue()


def test_avatar_defaults_and_roundtrip(client):
    headers = identity(client)
    me = client.get('/api/me', headers=headers).json()
    assert me['has_avatar'] is False and me['avatar_version'] is None
    assert client.get('/api/me/avatar', headers=headers).status_code == 404

    r = client.post('/api/me/avatar', headers=headers,
                    files={'file': ('me.png', png_bytes(), 'image/png')})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body['has_avatar'] is True and body['avatar_version']

    image = client.get('/api/me/avatar', headers=headers)
    assert image.status_code == 200
    assert image.headers['content-type'] == 'image/jpeg'
    with Image.open(io.BytesIO(image.content)) as avatar:
        assert avatar.size == (256, 256)
        assert avatar.getpixel((128, 128))[0] > 150

    other = identity(client, '乙')
    assert client.get('/api/me/avatar', headers=other).status_code == 404
    assert client.get('/api/me', headers=other).json()['has_avatar'] is False


def test_avatar_requires_auth_and_valid_image(client):
    assert client.get('/api/me/avatar').status_code == 401
    assert client.post('/api/me/avatar', files={'file': ('x.png', png_bytes(), 'image/png')}).status_code == 401
    headers = identity(client)
    bad = client.post('/api/me/avatar', headers=headers,
                      files={'file': ('bad.txt', b'not an image', 'text/plain')})
    assert bad.status_code == 422
    tiny = client.post('/api/me/avatar', headers=headers,
                       files={'file': ('tiny.png', png_bytes((10, 10)), 'image/png')})
    assert tiny.status_code == 422
    big = client.post('/api/me/avatar', headers=headers,
                      files={'file': ('big.png', b'0' * (5 * 1024 * 1024 + 1), 'image/png')})
    assert big.status_code == 413
    assert client.get('/api/me', headers=headers).json()['has_avatar'] is False


def test_avatar_replace_and_remove(client):
    headers = identity(client)
    first = client.post('/api/me/avatar', headers=headers,
                        files={'file': ('a.png', png_bytes(color=(200, 30, 30)), 'image/png')})
    assert first.status_code == 200
    second = client.post('/api/me/avatar', headers=headers,
                         files={'file': ('b.png', png_bytes(color=(30, 30, 200)), 'image/png')})
    assert second.status_code == 200
    assert second.json()['has_avatar'] is True
    image = client.get('/api/me/avatar', headers=headers)
    with Image.open(io.BytesIO(image.content)) as avatar:
        pixel = avatar.getpixel((128, 128))
        assert pixel[2] > pixel[0]

    removed = client.delete('/api/me/avatar', headers=headers)
    assert removed.status_code == 200 and removed.json()['has_avatar'] is False
    assert removed.json()['avatar_version'] is None
    assert client.get('/api/me/avatar', headers=headers).status_code == 404


def test_avatar_survives_registration_and_is_deleted_with_account(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as client:
        r = client.post('/api/auth/guest', json={'name': '小甲'})
        headers = {'Authorization': 'Bearer ' + r.json()['token']}
        assert client.post('/api/me/avatar', headers=headers,
                           files={'file': ('a.png', png_bytes(), 'image/png')}).status_code == 200
        registered = client.post('/api/auth/register', headers=headers,
                                 json={'username': 'avatar_tester', 'password': 'password-123', 'name': '小甲'})
        assert registered.status_code == 200
        assert registered.json()['has_avatar'] is True
        files = list((tmp_path / 'private' / 'avatars').glob('*.jpg'))
        assert len(files) == 1
        user_id = registered.json()['id']
        deleted = client.request('DELETE', '/api/account', headers=headers, json={'account_id': user_id})
        assert deleted.status_code == 200
        assert not (tmp_path / 'private' / 'avatars' / f'{user_id}.jpg').exists()


def test_avatar_disallows_unlisted_raster_and_preserves_previous_on_error(client):
    headers=identity(client)
    url='/api/me/avatar'
    assert client.post(url,headers=headers,files={'file':('a.png',png_bytes(),'image/png')}).is_success
    before=client.get(url,headers=headers).content
    bmp=io.BytesIO()
    Image.new('RGB',(45,45),'blue').save(bmp,'BMP')
    rejected=client.post(url,headers=headers,files={'file':('photo.jpg',bmp.getvalue(),'image/jpeg')})
    assert rejected.status_code==422
    assert client.get(url,headers=headers).content==before
