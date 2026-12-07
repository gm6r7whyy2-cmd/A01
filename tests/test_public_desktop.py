import base64
import hashlib
import secrets
from datetime import datetime, timezone
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit

import pytest
from aiohttp.test_utils import TestClient, TestServer

from personal_agent import desktop_campaign, desktop_updates
from public_service import server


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
