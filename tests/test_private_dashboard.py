import io
import json

import pytest

from personal_agent import server_install, world_widgets


def test_widgets_persist_order_and_hidden_sections(monkeypatch, tmp_path):
    monkeypatch.setattr(world_widgets, 'STORE', tmp_path / 'widgets.json')
    first = world_widgets.change('save', {'kind': 'instagram', 'title': 'Insights'})['widgets'][0]
    second = world_widgets.change('save', {
        'kind': 'json', 'title': 'Budget', 'url': 'https://example.org/info.json', 'field': 'data.total',
    })['widgets'][1]
    world_widgets.change('visibility', {'id': 'news', 'visible': False})
    world_widgets.change('move', {'id': second['id'], 'direction': 'up'})
    assert world_widgets.load() == {'widgets': [second, first], 'hidden': ['news']}
    assert world_widgets.change('remove', {'id': first['id']})['widgets'] == [second]
    with pytest.raises(ValueError):
        world_widgets.https('https://example.org/?%74oken=secret-fixture')
    with pytest.raises(ValueError):
        world_widgets.feed(b'<!DOCTYPE rss SYSTEM "file:///tmp/example"><rss />')
    assert world_widgets.web_rows(b'<div id="total">Posts <script>alert(1)</script><b>23</b></div>', '#total') == [
        {'label': 'Posts 23'}]


def test_private_server_import_stages_a_new_profile_without_overwriting(monkeypatch, tmp_path):
    home = tmp_path / 'profile'
    home.mkdir()
    monkeypatch.setattr(server_install, 'APP_HOME', home)
    bad = server_install.bundle({'config.json': b'{}', '.env': b'', '../outside.txt': b'do not write'})
    with pytest.raises(ValueError):
        server_install.restore(io.BytesIO(bad))
    assert not (home / 'config.json').exists() and not (tmp_path / 'outside.txt').exists()
    project = 'a' * 32
    archive = server_install.bundle({'config.json': b'{}', '.env': b'', 'data/world-widgets.json': b'{}',
                                    'projects.json': json.dumps([{'id': project, 'name': 'Demo'}]).encode(),
                                    f'project-files/{project}/README.md': b'Example'})
    assert server_install.restore(io.BytesIO(archive)) == {'ok': True}
    item = json.loads((home / 'projects.json').read_text())[0]
    assert (tmp_path / 'projects' / project / 'README.md').read_text() == 'Example'
    assert item['path'] == str(tmp_path / 'projects' / project)
    with pytest.raises(ValueError):
        server_install.restore(io.BytesIO(archive))
