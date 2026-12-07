import asyncio
import base64
import hashlib
import secrets
from contextlib import closing
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit

import pytest
from aiohttp.test_utils import TestClient, TestServer

from personal_agent import desktop_campaign, desktop_updates
from public_service import instagram_schedule, server


async def test_only_originating_desktop_can_finish_login(monkeypatch):
    monkeypatch.setenv('A01_PUBLIC_ORIGIN', 'https://connect.example.org')
    monkeypatch.setenv('INSTAGRAM_APP_ID', '1234')
    monkeypatch.setenv('INSTAGRAM_APP_SECRET', 'fixture')
    exchange = AsyncMock(return_value={'access_token':'demo', 'expires_in':3600})
    monkeypatch.setattr(server, 'exchange', exchange)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    async with TestClient(TestServer(server.create_app())) as client:
        response = await client.get('/instagram/start', params={'port':'12345','challenge':challenge}, allow_redirects=False)
        query = parse_qs(urlsplit(response.headers['Location']).query)
        assert 'force_authentication' not in query
        state = query['state'][0]
        callback = dict(state=state, code='fake-code')
        assert (await client.get('/instagram/callback', params=callback)).status == 400
        redirect = await client.get('/instagram/callback', params=callback, cookies={server.COOKIE:state}, allow_redirects=False)
        location = urlsplit(redirect.headers['Location'])
        assert location.netloc == '127.0.0.1:12345'
        ticket = parse_qs(location.query)['ticket'][0]
        bad = await client.post('/instagram/redeem', json=dict(ticket=ticket, verifier=secrets.token_urlsafe(48)))
        assert bad.status == 403
        data = dict(ticket=ticket, verifier=verifier)
        assert (await (await client.post('/instagram/redeem', json=data)).json())['access_token'] == 'demo'
        assert (await client.post('/instagram/redeem', json=data)).status == 403
        exchange.assert_awaited_once()
        response = await client.get('/instagram/start', params={'port': '12345', 'challenge': challenge,
                                                               'switch_account': '1'}, allow_redirects=False)
        assert parse_qs(urlsplit(response.headers['Location']).query)['force_authentication'] == ['1']


async def test_unified_login_keeps_meta_token_on_server(monkeypatch, tmp_path):
    monkeypatch.setenv('A01_PUBLIC_ORIGIN', 'https://connect.example.org')
    monkeypatch.setenv('A01_STATE_DIR', str(tmp_path))
    monkeypatch.setenv('META_APP_ID', '1234')
    monkeypatch.setenv('META_APP_SECRET', 'fixture')
    monkeypatch.setenv('META_INSTAGRAM_CONFIG_ID', '4567')
    exchange = AsyncMock(return_value=('example-provider-credential', '77', '123'))
    monkeypatch.setattr(server, 'unified_exchange', exchange)
    verifier = secrets.token_urlsafe(48)
    async with TestClient(TestServer(server.create_app())) as client:
        health = await (await client.get('/health')).json()
        assert health['unified_login'] and not health['instagram_login']
        start = await client.get('/instagram/start', params={
            'provider': 'unified', 'port': '12345', 'challenge': server.proof(verifier)}, allow_redirects=False)
        login = urlsplit(start.headers['Location'])
        assert login.netloc == 'www.facebook.com'
        query = parse_qs(login.query)
        assert query['config_id'] == ['4567']
        state = query['state'][0]
        callback = await client.get('/instagram/callback', params={'state': state, 'code': 'example-code'},
                                    cookies={server.COOKIE: state}, allow_redirects=False)
        ticket = parse_qs(urlsplit(callback.headers['Location']).query)['ticket'][0]
        result = await (await client.post('/instagram/redeem', json={'ticket': ticket, 'verifier': verifier})).json()
        assert result['account'] == '123' and result['login'] == 'unified'
        assert 'access_token' not in result and result['session'] != 'example-provider-credential'
        headers = {'Authorization': 'Bearer ' + result['session']}
        assert (await client.post('/instagram/graph', headers=headers, json={
            'method':'GET', 'path':'123', 'values':{'fields':'access_token'}})).status == 400
        assert (await client.post('/instagram/graph', headers=headers, json={
            'method':'GET', 'path':'999/media', 'values':{}})).status == 403
        assert (await client.post('/instagram/disconnect', headers=headers)).status == 200
        assert (await client.post('/instagram/graph', headers=headers)).status == 401


@pytest.fixture
def instagram_broker(monkeypatch, tmp_path):
    for name, value in {'A01_PUBLIC_ORIGIN': 'https://connect.example.org', 'A01_STATE_DIR': str(tmp_path),
                        'META_APP_ID': '1234', 'META_APP_SECRET': 'fixture',
                        'META_INSTAGRAM_CONFIG_ID': '4567'}.items():
        monkeypatch.setenv(name, value)
    app = server.create_app()
    sessions = [secrets.token_urlsafe(32) for _ in range(2)]
    with closing(server.connection_db()) as db, db:
        for index, key in enumerate(sessions, 1):
            db.execute('INSERT INTO instagram_session VALUES (?, ?, ?, ?, ?)',
                       (server.session_key(key), f'token-{index}', str(index), str(index * 100), '4567'))
    return app, [{'Authorization': 'Bearer ' + key} for key in sessions]


async def test_dm_uses_authorized_thread_and_never_returns_graph_paging_urls(monkeypatch, instagram_broker):
    app, (owner, _) = instagram_broker
    parties = {'data': [{'id': '100', 'username': 'owner'}, {'id': '200', 'username': 'contact'}]}
    meta = AsyncMock(side_effect=[
        (200, {'data': [{'id': 't_123', 'participants': parties}],
               'paging': {'next': 'https://graph.example/?access_token=private', 'cursors': {'after': 'next'}}}),
        (200, {'id': 't_123', 'participants': parties}),
        (200, {'id': 't_123', 'participants': parties}),
        (200, {'message_id': 'receipt', 'recipient_id': '200'}),
    ])
    monkeypatch.setattr(server, 'meta_request', meta)
    async with TestClient(TestServer(app)) as client:
        inbox = await client.post('/instagram/dm', headers=owner, json={'operation': 'inbox'})
        body = await inbox.json()
        assert body['next'] == 'next' and 'private' not in str(body)
        assert body['items'][0]['username'] == 'contact'
        reply = {'operation': 'reply', 'thread': 't_123', 'recipient': '201', 'text': 'Owner reply'}
        assert (await client.post('/instagram/dm', headers=owner, json=reply)).status == 403
        reply['recipient'] = '200'
        response = await client.post('/instagram/dm', headers=owner, json=reply)
        assert await response.json() == {'message_id': 'receipt'}
        assert meta.await_args.args[2:5] == ('token-1', 'POST', '100/messages')
        assert meta.await_args.kwargs['json_data'] == {
            'recipient': {'id': '200'}, 'message': {'text': 'Owner reply'}}


async def test_schedule_is_account_scoped_idempotent_and_reconciles_publish_timeout(monkeypatch, instagram_broker):
    app, (owner, other) = instagram_broker
    clock = [2_000_000_000]
    monkeypatch.setattr(instagram_schedule, 'time', type('Clock', (), {'time': lambda: clock[0]}))
    app.cleanup_ctx.clear()  # Advance worker ticks deterministically below.
    now = clock[0]
    payload = {'operation': 'create', 'at': now + 180, 'kind': 'photo',
               'media': [{'kind': 'photo', 'url': 'https://example.com/photo.jpg'}], 'caption': 'Fixture'}
    async with TestClient(TestServer(app)) as client:
        create = await client.post('/instagram/schedule', headers=owner, json=payload)
        job = await create.json()
        duplicate = await client.post('/instagram/schedule', headers=owner, json=payload)
        assert await duplicate.json() == job
        outsider = await client.post('/instagram/schedule', headers=other, json={'operation': 'list'})
        assert await outsider.json() == {'items': []}
        cancel = await client.post('/instagram/schedule', headers=other, json={'operation': 'cancel', 'id': job['id']})
        assert cancel.status == 409
        meta = AsyncMock(side_effect=[
            (200, {'id': '123'}),
            (200, {'status_code': 'FINISHED'}),
            TimeoutError(),
            (200, {'status_code': 'PUBLISHED'}),
        ])
        monkeypatch.setattr(server, 'meta_request', meta)
        reconciled = asyncio.Event()

        async def step(_seconds):
            clock[0] += 180
            if meta.await_count == 4:
                reconciled.set()
                await asyncio.Future()

        monkeypatch.setattr(instagram_schedule, 'asyncio', SimpleNamespace(
            sleep=step, create_task=asyncio.create_task, CancelledError=asyncio.CancelledError))
        worker_app = server.create_app()
        lifecycle = worker_app.cleanup_ctx[-1](worker_app)
        # Run the actual worker across container creation, an ambiguous submit, and reconciliation.
        await anext(lifecycle)
        await asyncio.wait_for(reconciled.wait(), 2)
        with pytest.raises(StopAsyncIteration):
            await anext(lifecycle)
        status = await client.post('/instagram/schedule', headers=owner, json={'operation': 'list'})
        assert (await status.json())['items'][0]['status'] == 'published'
        assert sum(call.args[4] == '100/media_publish' for call in meta.await_args_list) == 1


def test_only_newer_complete_release_from_project_is_eligible():
    name = 'A01-Setup.exe'
    base = 'https://github.com/xamidjonovk/A01/releases/download/v1.10.0/'
    row = {'name':name, 'browser_download_url':base + name, 'size':200, 'digest':'sha256:' + 'a'*64}
    release = {'tag_name':'v1.10.0','assets':[row]}
    assert desktop_updates.release_asset(release, '1.9.9', name)['version'] == '1.10.0'
    assert desktop_updates.release_asset(release, '1.10.0', name) is None
    assert desktop_updates.release_asset(dict(release, prerelease=True), '1.9.9', name) is None
    for changed in [dict(row, digest=None), dict(row, browser_download_url='https://example.org/file')]:
        with pytest.raises(ValueError):
            desktop_updates.release_asset(dict(release, assets=[changed]), '1.9.9', name)


def test_verified_download_rejects_modified_payload(monkeypatch, tmp_path):
    from io import BytesIO
    class Response(BytesIO):
        def geturl(self):
            return 'https://github.com/test'
    monkeypatch.setattr(desktop_updates, 'urlopen', lambda *a, **kw: Response(b'different'))
    with pytest.raises(ValueError, match='summasi'):
        desktop_updates.download(dict(url='https://github.com/test', digest='0'*64, size=9), tmp_path/'package')


def test_campaign_has_bounded_display_period():
    ad = dict(enabled=True, id='december', text='Demo', url='https://example.org',
              starts_at='2026-12-01T00:00:00Z', ends_at='2027-01-01T00:00:00Z')
    now = datetime(2026,12,7,tzinfo=timezone.utc)
    assert desktop_campaign.active(ad, now)['id'] == ad['id']
    for changed in [dict(ad, enabled=False), dict(ad, ends_at='2026-12-05T00:00:00Z'), dict(ad, url='file:///a')]:
        assert desktop_campaign.active(changed, now) is None


async def test_admin_targets_campaign_and_only_counts_opted_in_installations(monkeypatch, tmp_path):
    token = secrets.token_urlsafe(40)
    monkeypatch.setenv('A01_PUBLIC_ORIGIN', 'https://connect.example.org')
    monkeypatch.setenv('A01_STATE_DIR', str(tmp_path))
    monkeypatch.setenv('A01_ADMIN_TOKEN', token)
    auth = {'Authorization': 'Bearer ' + token}
    async with TestClient(TestServer(server.create_app())) as client:
        assert (await client.get('/admin/api/analytics')).status == 401
        assert (await client.get('/admin')).status == 200
        now = datetime.now(timezone.utc)
        result = await client.post('/admin/api/campaigns', headers=auth, json={
            'kind': 'message', 'title': 'Update', 'text': 'New functions', 'platform': 'windows',
            'min_version': '0.12.25', 'starts_at': (now - timedelta(hours=1)).isoformat(),
            'ends_at': (now + timedelta(hours=1)).isoformat()})
        assert result.status == 200
        for platform, version, expected in [('windows', '0.12.24', 0), ('windows', '0.12.25', 1), ('macos', '0.12.25', 0)]:
            result = await client.get('/desktop/campaigns', params={'platform': platform, 'version': version})
            assert len((await result.json())['items']) == expected
        key = secrets.token_hex(32)
        options = {'key': key, 'platform': 'windows', 'version': '0.12.25'}
        for _ in range(2):
            assert (await client.post('/desktop/installation', json=options)).status == 200
        report = await (await client.get('/admin/api/analytics', headers=auth)).json()
        assert report['totals'] == {'retained': 1, 'active_day': 1, 'active_month': 1}
        assert report['versions'] == [{'platform': 'windows', 'version': '0.12.25', 'total': 1}]
        assert key not in str(report)
        assert (await client.post('/desktop/installation', json={'key': key, 'withdraw': True})).status == 200
        report = await (await client.get('/admin/api/analytics', headers=auth)).json()
        assert report['totals']['retained'] == 0
