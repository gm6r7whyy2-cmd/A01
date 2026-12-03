import asyncio
import io
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from hermes_personal_agent import desktop_cameras, desktop_live
from hermes_personal_agent.camera_onvif import resolve


def test_camera_profile_keeps_credentials_out_of_bridge(tmp_path):
    cameras = desktop_cameras.DesktopCameras(tmp_path)
    data = cameras.save({'name': 'Hovli', 'kind': 'stream', 'url': 'rtsp://user:secret@192.168.1.20:554/cam'})
    row, = data['cameras']
    assert row == {'id': data['selected'], 'name': 'Hovli', 'kind': 'stream'}
    with pytest.raises(ValueError, match='Bu nomdagi kamera bor'):
        cameras.save({'name': 'hovli', 'kind': 'snapshot', 'url': 'http://192.168.1.20/other.jpg'})
    cameras.save({'id': row['id'], 'name': 'Darvoza'})
    reopened = desktop_cameras.DesktopCameras(tmp_path)
    assert reopened.list()['cameras'][0]['name'] == 'Darvoza'
    assert reopened._rows()[0]['url'] == 'rtsp://user:secret@192.168.1.20:554/cam'
    assert reopened.remove(row['id'])['cameras'] == []
    with pytest.raises(ValueError, match='manzilini tekshiring'):
        cameras.save({'name': 'Mahalliy fayl', 'kind': 'stream', 'url': 'file:///local.mp4'})


@pytest.fixture
def camera_http():
    Image = pytest.importorskip('PIL.Image')
    encoded = io.BytesIO()
    Image.new('RGB', (64, 48), '#4c8570').save(encoded, format='JPEG')
    jpeg = encoded.getvalue()
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            if self.path == '/shot.jpg':
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Content-Length', str(len(jpeg)))
                self.end_headers()
                self.wfile.write(jpeg)
                return
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            try:
                for _ in range(120):
                    self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: '
                                     + str(len(jpeg)).encode() + b'\r\n\r\n' + jpeg + b'\r\n')
                    time.sleep(.05)
            except (ConnectionResetError, BrokenPipeError):
                pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers['Content-Length']))
            requests.append(body)
            if b'GetCapabilities' in body:
                payload = f'<Media><XAddr>http://0.0.0.0:{self.server.server_port}/media</XAddr></Media>'
            elif b'GetProfiles' in body:
                payload = '<Profiles token="profile"><VideoEncoderConfiguration/></Profiles>'
            else:
                assert b'ProfileToken' in body and b'>profile<' in body
                payload = '<MediaUri><Uri>rtsp://0.0.0.0:8554/camera</Uri></MediaUri>'
            self.send_response(200)
            self.end_headers()
            self.wfile.write(('<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"><s:Body>'
                              + payload + '</s:Body></s:Envelope>').encode())

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}', requests
        finally:
            server.shutdown()
            thread.join()


def test_onvif_uses_owner_host_and_video_profile(camera_http):
    address, requests = camera_http
    assert resolve(address + '/onvif/device_service', 'u@home', 'p:/') == 'rtsp://u%40home:p%3A%2F@127.0.0.1:8554/camera'
    assert len(requests) == 3
    assert all(b'PasswordDigest' in body and b'>p:/<' not in body for body in requests)


def test_live_stream_and_snapshot_reach_analysis(camera_http, tmp_path, monkeypatch):
    try:
        desktop_cameras.ffmpeg_path()
    except RuntimeError:
        pytest.skip('Camera decoding requires FFmpeg')
    address, _ = camera_http
    cameras = desktop_cameras.DesktopCameras(tmp_path)
    monkeypatch.setattr(desktop_cameras, 'vision_provider', lambda preferred=None: ('gemini', 'fixture'))
    received = Mock(return_value='Darvoza ko‘rinmoqda.')
    monkeypatch.setattr(desktop_cameras, 'analyze', received)
    try:
        live = cameras.save({'name': 'Hovli', 'kind': 'stream', 'url': address + '/mjpeg'})['selected']
        snapshot = cameras.save({'name': 'Darvoza', 'kind': 'snapshot', 'url': address + '/shot.jpg'})['selected']
        known = {live: '', snapshot: ''}
        cameras.frames(known)
        result = cameras.ask('Nima ko‘rinmoqda?', names=['Hovli', 'Darvoza'])
        assert result['answer'] == 'Darvoza ko‘rinmoqda.'
        assert [item['name'] for item in result['frames']] == ['Hovli', 'Darvoza']
        for _, frame in received.call_args.args[3]:
            assert frame.jpeg.startswith(b'\xff\xd8')
        previews = cameras.frames(known)
        assert all(row.get('jpeg') and row['at'] for row in previews)
        assert all('url' not in row for row in previews)
        with pytest.raises(ValueError, match='aniq nomi'):
            cameras.ask('Nima ko‘rinmoqda?', names=['Boshqa joy'])
        assert received.call_count == 1
    finally:
        cameras.close()


def test_stale_frame_is_not_eligible():
    feed = desktop_cameras.Feed('rtsp://127.0.0.1/cam', False)
    feed.frame = desktop_cameras.Frame(b'old', 'old', time.monotonic() - 60, 'old')
    with pytest.raises(ValueError, match='Kadr olinmadi'):
        feed.wait(time.monotonic())


async def test_voice_can_query_camera_without_screen_share():
    camera_service = Mock()
    camera_service.ask.return_value = {'answer': 'Hovli bo‘sh.', 'frames': []}
    assistant = desktop_live.DesktopLive(Mock(), cameras=camera_service)
    config = desktop_live.session_config('voice', 'Puck', cameras=True)
    assert 'ask_home_cameras' in {d.name for tool in config.tools for d in tool.function_declarations}
    requests = asyncio.Queue()
    await requests.put(SimpleNamespace(id='camera', name='ask_home_cameras',
                                       args={'question': 'Hovlida nima bor?', 'names': ['Hovli']}))
    session = SimpleNamespace(send_tool_response=AsyncMock(side_effect=asyncio.CancelledError))
    with pytest.raises(asyncio.CancelledError):
        await assistant._tools(session, requests)
    camera_service.ask.assert_called_once()
    assert session.send_tool_response.call_args.kwargs['function_responses'][0].response['answer'] == 'Hovli bo‘sh.'
