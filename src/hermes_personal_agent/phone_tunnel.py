"""A trusted HTTPS origin for the dedicated, authenticated phone service."""

import asyncio
import os
import re
import shutil
import subprocess
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


# localhost.run publishes this ED25519 host key fingerprint in its security docs.
HOST_KEY = 'localhost.run ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILVqOuSMnyeGDVO1lG6EaG5In/dXABCchhmHKkuRU2s9'


def managed_origin():
    value = os.environ.get('HPA_PHONE_PUBLIC_ORIGIN', '').strip().rstrip('/')
    if not value:
        return None
    url = urlsplit(value)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:
        raise ValueError('HPA_PHONE_PUBLIC_ORIGIN uchun HTTPS asosiy manzilini kiriting.')
    return value


def reachable(url, nonce):
    try:
        probe = Request(url + '/health/' + nonce, headers={'User-Agent':'AgentOS/1.0'})
        with urlopen(probe, timeout=3) as response:
            return response.url == probe.full_url and response.read(80).decode() == nonce
    except (OSError, ValueError):
        return False


async def start_tunnel(root, port):
    executable = shutil.which('ssh')
    if not executable:
        raise RuntimeError('Telefon ulanishi uchun kompyuterda OpenSSH Client kerak.')
    (root / 'phone-relay-known-hosts').write_text(HOST_KEY + '\n', encoding='ascii')
    process = await asyncio.create_subprocess_exec(
        executable, '-F', 'none', '-T', '-o', 'BatchMode=yes', '-o', 'ExitOnForwardFailure=yes',
        '-o', 'StrictHostKeyChecking=yes', '-o', 'UserKnownHostsFile=phone-relay-known-hosts',
        '-o', 'GlobalKnownHostsFile=none', '-o', 'ServerAliveInterval=20',
        '-o', 'ConnectTimeout=8', '-o', 'IdentityAgent=none',
        '-R', f'80:127.0.0.1:{port}', 'nokey@localhost.run',
        cwd=root, stdin=subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
    )
    try:
        async with asyncio.timeout(18):
            while line := await process.stdout.readline():
                match = re.search(rb'https://[a-z0-9-]+\.app\.lhr\.life\b', line)
                if match:
                    return match.group().decode(), process, asyncio.create_task(drain(process.stdout))
    except TimeoutError:
        pass
    except BaseException:
        await stop_tunnel(process)
        raise
    await stop_tunnel(process)
    raise RuntimeError('Telefon uchun HTTPS manzil ochilmadi. Internet ulanishini tekshiring.')


async def drain(stdout):
    while await stdout.read(8192):
        pass


async def stop_tunnel(process):
    if process and process.returncode is None:
        try:
            process.terminate()
        except ProcessLookupError:
            return
        try:
            await asyncio.wait_for(process.wait(), 4)
        except TimeoutError:
            process.kill()
            await process.wait()
