from datetime import datetime, timedelta, timezone
import asyncio
from unittest.mock import AsyncMock

import pytest

from personal_agent import instagram, instagram_studio


@pytest.fixture
def studio(monkeypatch, tmp_path):
    monkeypatch.setattr(instagram_studio, 'STATE', tmp_path)
    return instagram_studio.Studio(lambda: None)


async def test_cancel_browser_login_releases_studio(studio, monkeypatch):
    from personal_agent import instagram_login

    started = asyncio.Event()

    async def waiting(*, switch_account=False):
        started.set()
        await asyncio.Future()

    monkeypatch.setattr(instagram_login, 'login', waiting)
    connect = asyncio.create_task(studio.handle('login', {}))
    await started.wait()
    assert await studio.handle('login-cancel', {}) == {'cancelled': True}
    assert await connect == {'cancelled': True}
    assert await studio.handle('login-cancel', {}) == {'cancelled': False}
    assert not studio.write.locked()


async def test_unified_profile_uses_only_a01_session(monkeypatch):
    monkeypatch.setenv('A01_PUBLIC_ORIGIN', 'https://connect.example.org')
    exchange = AsyncMock(return_value={'username': 'example_brand', 'id': '42'})
    monkeypatch.setattr(instagram.Instagram, 'exchange', exchange)
    profile = await instagram.Instagram('opaque-session', 'unified', '42').identity()
    assert profile['username'] == 'example_brand'
    exchange.assert_awaited_once_with('POST', 'https://connect.example.org/instagram/graph',
        payload={'method':'GET', 'path':'42', 'values':{'fields':instagram.PROFILE}},
        headers={'Authorization':'Bearer opaque-session'})


async def test_media_creation_and_publish_are_separate(studio):
    client = AsyncMock()
    client.container.side_effect = ['111', '222', '333']
    client.container_status.return_value = 'FINISHED'
    client.publish.return_value = {'id': '456'}
    client.request.return_value = {'permalink': 'https://www.instagram.com/p/example/'}
    result = await studio.prepare(client, {'id': '123', 'username': 'company'}, {
        'kind': 'carousel', 'url': 'https://media.example/1.jpg\nhttps://media.example/2.jpg', 'caption': 'Caption'})
    assert result['phase'] == 'prepared'
    assert client.container.await_args.args[1] == {'media_type': 'CAROUSEL', 'children': '111,222', 'caption': 'Caption'}
    client.publish.assert_not_awaited()
    with pytest.raises(ValueError):
        await studio.finish(client, '987', {'container': '333', 'publish': True})
    await studio.finish(client, '123', {'container': '333'})
    client.publish.assert_not_awaited()
    result = await studio.finish(client, '123', {'container': '333', 'publish': True})
    client.publish.assert_awaited_once_with('123', '333')
    assert result['post'] == '456'
    assert result['phase'] == 'published'


async def test_uncertain_publish_is_not_repeated(studio):
    studio.state['draft'] = {'owner': '123', 'container': '555', 'phase': 'prepared'}
    client = AsyncMock()
    client.container_status.return_value = 'FINISHED'
    client.publish.side_effect = instagram.InstagramError('Network timeout', uncertain=True)
    with pytest.raises(instagram.InstagramError):
        await studio.finish(client, '123', {'container': '555', 'publish': True})
    with pytest.raises(ValueError, match='holatini'):
        await studio.finish(client, '123', {'container': '555', 'publish': True})
    client.publish.assert_awaited_once()
    client.container_status.return_value = 'PUBLISHED'
    assert (await studio.finish(client, '123', {'container': '555'}))['phase'] == 'published'


async def test_auto_reply_skips_old_own_and_previously_handled_comments(studio):
    now = datetime.now(timezone.utc)
    studio.state['rule'] = {'enabled': True, 'owner': '123', 'media': '555', 'keyword': 'narx',
                            'reply': 'Saytdagi narxlarni ko‘ring.', 'since': (now - timedelta(minutes=2)).timestamp()}
    rows = [
        {'id': '11', 'text': 'Narx qancha?', 'timestamp': now.isoformat(), 'from': {'username': 'visitor'}},
        {'id': '22', 'text': 'Narx qancha?', 'timestamp': now.isoformat(), 'from': {'username': 'owner'}},
        {'id': '33', 'text': 'Narx qancha?', 'timestamp': (now - timedelta(days=2)).isoformat(), 'from': {'username': 'visitor'}},
        {'id': '44', 'text': 'Narxlarni ko‘rdim', 'timestamp': now.isoformat(), 'from': {'username': 'visitor'}},
    ]
    client = AsyncMock()
    client.comments.return_value = {'items': rows, 'next': None}
    client.reply.return_value = {'id': '66'}
    studio.owned = AsyncMock(return_value=(client, {'id': '123', 'username': 'owner'}))
    await studio.scan()
    await studio.scan()
    client.reply.assert_awaited_once_with('11', 'Saytdagi narxlarni ko‘ring.')
    assert studio.state['rule']['sent'] == 1


async def test_one_linked_account_and_owned_media_scope(studio):
    client = AsyncMock()
    client.posts.return_value = {'items': [{'id': '555'}], 'next': None}
    client.comments.return_value = {'items': [{'id': '111'}], 'next': None}
    studio.owned = AsyncMock(return_value=(client, {'id':'123', 'username': 'company'}))
    await studio.handle('profile', {})
    await studio.handle('comments', {'media': '555'})
    with pytest.raises(ValueError):
        await studio.handle('hide', {'media': '555', 'comment': '222', 'hidden': True})
    assert client.hide.await_count == 0
    await studio.handle('hide', {'media': '555', 'comment': '111', 'hidden': True})
    client.hide.assert_awaited_once_with('111', True)


async def test_facebook_system_user_token_finds_granted_instagram_account(monkeypatch, tmp_path):
    # Unified login (Facebook Login for Business) tokens belong to a system user, not a Page.
    profile = {'id': '17841400000000001', 'username': 'company', 'media_count': 3}
    rejected = instagram.InstagramError('Meta so‘rovni rad etdi.')

    async def fake(self, path, **kwargs):
        if path == 'me':
            raise rejected
        if path == 'debug_token':
            return {'data': {'granular_scopes': [
                {'scope': 'instagram_basic', 'target_ids': [profile['id']]},
                {'scope': 'ads_read', 'target_ids': ['999']}]}}
        if path == profile['id']:
            return profile
        raise AssertionError(path)

    monkeypatch.setattr(instagram, 'CONNECTION', tmp_path / 'none.json')
    monkeypatch.setattr(instagram.Instagram, 'request', fake)
    assert (await instagram.Instagram('token', 'facebook').identity())['username'] == 'company'

    async def no_assets(self, path, **kwargs):
        if path in ('me', 'debug_token'):
            raise rejected
        if path == 'me/accounts':
            return {'data': []}
        if path == profile['id']:
            return profile
        raise AssertionError(path)

    monkeypatch.setattr(instagram.Instagram, 'request', no_assets)
    with pytest.raises(instagram.InstagramError, match='Professional profil'):
        await instagram.Instagram('token', 'facebook').identity()
    saved = tmp_path / 'instagram-account.json'
    saved.write_text('{"login": "facebook", "account": "%s"}' % profile['id'], encoding='utf-8')
    monkeypatch.setattr(instagram, 'CONNECTION', saved)
    assert (await instagram.Instagram('token', 'facebook').identity())['id'] == profile['id']


async def test_facebook_invalid_token_is_not_hidden_by_fallback(monkeypatch):
    async def fake(self, path, **kwargs):
        raise instagram.InstagramError('Instagram tokeni yaroqsiz yoki muddati tugagan. Hisobni qayta ulang.')

    monkeypatch.setattr(instagram.Instagram, 'request', fake)
    with pytest.raises(instagram.InstagramError, match='yaroqsiz'):
        await instagram.Instagram('token', 'facebook').identity()


@pytest.mark.parametrize('url', ['file:///tmp/post.jpg', 'https://localhost/a.jpg', 'https://127.0.0.1/a.jpg',
    'https://user@media.example/a.jpg', 'https://media.example:444/a.jpg', 'https://media.example/a\\b.jpg'])
def test_media_only_accepts_public_https(url):
    with pytest.raises(ValueError):
        instagram.media_url(url)
    assert instagram.media_url('https://media.example/image.jpg') == 'https://media.example/image.jpg'
