"""Document listings count pages in the database instead of loading their text."""

from fastapi.testclient import TestClient
from sqlalchemy import event

from coach.app import create_app
from coach.storage import Document


def test_list_endpoints_count_pages_without_fetching_page_text(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as client:
        token = client.post('/api/auth/guest', json={'name': '同学'}).json()['token']
        headers = {'Authorization': 'Bearer ' + token}
        owner = client.get('/api/me', headers=headers).json()['id']
        pages = [{'page': i, 'text': 'x' * 100} for i in range(1, 4)]
        with client.app.state.db() as db:
            db.add(Document(id='a' * 32, owner_id=owner, name='讲义.pdf', path='unused', pages=pages))
            db.commit()
            engine = db.get_bind()

        selects = []

        def track(conn, cursor, statement, parameters, context, executemany):
            if 'FROM documents' in statement:
                selects.append(statement)

        event.listen(engine, 'before_cursor_execute', track)
        try:
            listed = client.get('/api/documents', headers=headers)
            study = client.get('/api/study-state', headers=headers)
        finally:
            event.remove(engine, 'before_cursor_execute', track)

        assert listed.status_code == 200
        assert listed.json()[0]['pages'] == 3
        assert study.status_code == 200
        assert study.json()['documents'] == listed.json()
        assert len(selects) == 2
        assert all('json_array_length(documents.pages)' in statement for statement in selects)
