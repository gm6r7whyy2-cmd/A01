"""Owner-paired mobile access to the desktop profile."""

import asyncio
import base64
import datetime
import hmac
import ipaddress
import json
import secrets
import os
import ssl
import threading
import time
from io import BytesIO
from pathlib import Path

from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from .setup_wizard import private_json

PHONE_ASSETS = {
    '/pair': 'phone.html',
    '/pair.css': 'phone.css',
    '/pair.js': 'phone.js',
    '/phone.webmanifest': 'phone.webmanifest',
    '/phone-sw.js': 'phone-sw.js',
    '/phone-icon.png': 'phone-icon.png',
    '/phone-icon-512.png': 'phone-icon-512.png',
    '/phone-geist.ttf': 'geist.ttf',
}


def phone_ca(root):
    keyfile, certfile = root / 'phone-ca.key', root / 'phone-ca.crt'
    if keyfile.exists() and certfile.exists():
        key = serialization.load_pem_private_key(keyfile.read_bytes(), password=None)
        return key, x509.load_pem_x509_certificate(certfile.read_bytes())
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'AgentOS Local CA')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
            .sign(key, hashes.SHA256()))
    keyfile.touch(mode=0o600, exist_ok=True)
    keyfile.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return key, cert


def certificate(root, host=None):
    suffix = '' if not host else '-' + host
    keyfile, certfile = root / f"phone-tls{suffix}.key", root / f"phone-tls{suffix}.crt"
    valid = certfile.exists() and x509.load_pem_x509_certificate(certfile.read_bytes()).not_valid_after_utc > datetime.datetime.now(datetime.timezone.utc)
    if not keyfile.exists() or not valid:
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "AgentOS")])
        now = datetime.datetime.now(datetime.timezone.utc)
        issuer_key, issuer = phone_ca(root) if host else (key, None)
        builder = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(issuer.subject if issuer else name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=365 if host else 3650))
        )
        if host:
            builder = (builder.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False)
                       .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False))
        cert = builder.sign(issuer_key, hashes.SHA256())
        keyfile.touch(mode=0o600, exist_ok=True)
        keyfile.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile, keyfile)
    return ctx, x509.load_pem_x509_certificate(certfile.read_bytes()).fingerprint(
        hashes.SHA256()
    ).hex()


def app_for(token, tickets=None, health_nonce=None):
    tickets = {} if tickets is None else tickets

    @web.middleware
    async def authenticate(req, handler):
        if req.method in {'GET', 'HEAD'} and (req.path in PHONE_ASSETS or (
            health_nonce and req.path == '/health/' + health_nonce
        )):
            return await handler(req)
        if not hmac.compare_digest(
            req.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()
        ) and not (req.method == 'POST' and req.path == '/phone/link'):
            raise web.HTTPUnauthorized(headers={'Cache-Control': 'no-store'})
        try:
            response = await handler(req)
        except web.HTTPException as error:
            error.headers['Cache-Control'] = 'no-store'
            raise
        response.headers['Cache-Control'] = 'no-store'
        return response

    app = web.Application(middlewares=[authenticate], client_max_size=40000)

    async def landing(req):
        response = web.FileResponse(Path(__file__).parent / 'desktop' / PHONE_ASSETS[req.path], headers={
            'Cache-Control': 'no-cache', 'Referrer-Policy': 'no-referrer',
            'X-Content-Type-Options': 'nosniff',
            'Content-Security-Policy': "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        })
        if req.path == '/phone.webmanifest':
            response.content_type = 'application/manifest+json'
        return response

    async def link(req):
        try:
            key = (await req.json()).get('ticket')
        except (ValueError, AttributeError):
            raise web.HTTPBadRequest() from None
        expires = tickets.pop(key, 0) if isinstance(key, str) else 0
        if expires < time.monotonic():
            raise web.HTTPUnauthorized()
        return web.json_response({'token':token}, headers={'Cache-Control':'no-store'})

    async def handle(req):
        from .hermes_tasks import knowledge, run_task
        from .projects import all_projects, work

        action = req.match_info["action"]
        try:
            data = await req.json()
        except ValueError:
            raise web.HTTPBadRequest()
        if not isinstance(data, dict):
            raise web.HTTPBadRequest()
        text = data.get("text", "")
        if action == "status":
            return web.json_response(
                {
                    "projects": [
                        {"id": r["id"], "name": r["name"]} for r in all_projects()
                    ]
                }
            )
        if action == "news":
            from .hud_evidence import read_news

            return web.json_response(await asyncio.to_thread(read_news))
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 8000:
            raise web.HTTPBadRequest()
        if action == "search":
            result = await asyncio.to_thread(knowledge().search, text, 6)
            return web.json_response(
                {
                    "text": "\n\n".join(
                        r["title"] + "\n" + r["text"][:1200] for r in result["results"]
                    )
                    or "Mos bilim topilmadi."
                }
            )
        if action == "chat":
            result = (
                await work(data["project"], text)
                if data.get("project")
                else await run_task(text, session_key="android-owner")
            )
            return web.json_response(
                {
                    "text": result.get("text")
                    or result.get("error")
                    or "AI javobi olinmadi."
                },
                status=200 if result.get("ok") else 503,
            )
        raise web.HTTPNotFound()

    for path in PHONE_ASSETS:
        app.router.add_get(path, landing)
    app.router.add_post('/phone/link', link)
    if health_nonce:
        async def health(_):
            return web.Response(text=health_nonce, headers={'Cache-Control':'no-store'})
        app.router.add_get('/health/' + health_nonce, health)
    app.router.add_post("/phone/{action}", handle)
    return app


class PhoneLink:
    def __init__(self, root):
        self.root = root
        self.path = root / "phone-link.json"
        self.loop = asyncio.new_event_loop()
        self.runner = None
        self.tickets = {}
        self.web_tickets = {}
        self.web_runner = self.tunnel = self.tunnel_output = self.public_url = self.web_nonce = None
        self.lock = asyncio.Lock()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        if self.path.exists():
            asyncio.run_coroutine_threadsafe(self.restore(), self.loop)

    async def restore(self):
        async with self.lock:
            if self.path.exists():
                await self.start()

    async def start(self):
        if self.runner:
            return
        record = json.loads(self.path.read_text())
        ctx, _ = certificate(self.root, record['host'] if record.get('qr') else None)
        runner = web.AppRunner(app_for(record["token"], self.tickets), access_log=None)
        await runner.setup()
        try:
            await web.TCPSite(
                runner, record["host"], record["port"], ssl_context=ctx
            ).start()
        except BaseException:
            await runner.cleanup()
            raise
        self.runner = runner

    async def stop(self):
        if self.runner:
            await self.runner.cleanup()
            self.runner = None

    async def change(self, enable):
        async with self.lock:
            return await self._configure(enable)

    async def _configure(self, enable):
        if not enable:
            await self.stop_web()
            await self.stop()
            self.tickets.clear()
            self.path.unlink(missing_ok=True)
            return {"enabled": False}
        from .phone_tunnel import reachable

        alive = self.public_url and (not self.tunnel or self.tunnel.returncode is None)
        if not alive or not await asyncio.to_thread(reachable, self.public_url, self.web_nonce):
            await self.start_web()
        return self.web_code()

    async def start_web(self):
        from .phone_tunnel import managed_origin, reachable, start_tunnel

        await self.stop_web()
        origin = managed_origin()
        port = int(os.environ.get('HPA_PHONE_LOCAL_PORT', '18838')) if origin else 0
        nonce = secrets.token_urlsafe(20)
        token = secrets.token_urlsafe(32)
        self.web_runner = web.AppRunner(app_for(token, self.web_tickets, nonce), access_log=None)
        try:
            await self.web_runner.setup()
            site = web.TCPSite(self.web_runner, '127.0.0.1', port)
            await site.start()
            bound = self.web_runner.addresses[0][1]
            if not origin:
                origin, self.tunnel, self.tunnel_output = await start_tunnel(self.root, bound)
            deadline = time.monotonic() + 34
            while time.monotonic() < deadline:
                if await asyncio.to_thread(reachable, origin, nonce):
                    self.public_url = origin
                    self.web_nonce = nonce
                    return
                await asyncio.sleep(1)
            raise RuntimeError('Telefon uchun HTTPS manzil kompyuterga ulanmayapti.')
        except BaseException:
            await self.stop_web()
            raise

    async def stop_web(self):
        from .phone_tunnel import stop_tunnel

        await stop_tunnel(self.tunnel)
        if self.tunnel_output:
            await asyncio.gather(self.tunnel_output, return_exceptions=True)
        if self.web_runner:
            await self.web_runner.cleanup()
        self.web_runner = self.tunnel = self.tunnel_output = self.public_url = self.web_nonce = None
        self.web_tickets.clear()

    def web_code(self):
        import qrcode

        now = time.monotonic()
        self.web_tickets.clear()
        key = secrets.token_urlsafe(24)
        self.web_tickets[key] = now + 300
        image = BytesIO()
        pair_url = self.public_url + '/pair#' + key
        qrcode.make(pair_url).save(image, format='PNG')
        return {'enabled':True, 'qr':base64.b64encode(image.getvalue()).decode(), 'url':pair_url}

    async def stop_all(self):
        async with self.lock:
            await self.stop_web()
            await self.stop()

    def configure(self, enable):
        future = asyncio.run_coroutine_threadsafe(self.change(enable), self.loop)
        try:
            return future.result(105)
        except TimeoutError:
            future.cancel()
            raise ValueError('Telefon uchun HTTPS ulanishi vaqtida ochilmadi.') from None

    def close(self):
        try:
            asyncio.run_coroutine_threadsafe(self.stop_all(), self.loop).result(12)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(8)
            if not self.thread.is_alive():
                self.loop.close()
