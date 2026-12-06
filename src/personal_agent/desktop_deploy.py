"""Install the paired Telegram bot on a user-selected Linux Docker host."""
import base64
import hashlib
import io
import ipaddress
import json
import os
import re
import socket
import tarfile
from pathlib import Path

from filelock import FileLock, Timeout

from .setup_bot import record
from .voice_common import CONFIG, STATE, save_config

COMPOSE = """services:
  bot:
    build: .
    command: [telegram-bot]
    environment:
      A01_BOT_ONLY: "1"
    restart: unless-stopped
    init: true
    volumes:
      - agent-data:/home/agent/.hpa
      - hermes-data:/home/agent/.hermes
volumes:
  agent-data:
  hermes-data:
"""
FOLDER = '.local/share/yordamchi-bot'
PREFIX = 'umask 077; cd "$HOME/.local/share/yordamchi-bot" && '


def host_details(args):
    try:
        return str(ipaddress.ip_address(args.get('host', '').strip())), int(args.get('port') or 22)
    except ValueError:
        raise ValueError('VPS IP manzili va SSH portini tekshiring.') from None


def fingerprint(key):
    return 'SHA256:' + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip('=')


def ssh_probe(args):
    import paramiko
    host, port = host_details(args)
    if not 1 <= port <= 65535:
        raise ValueError('SSH port 1–65535 oralig‘ida bo‘lsin.')
    try:
        with socket.create_connection((host, port), timeout=8) as sock, paramiko.Transport(sock) as transport:
            transport.start_client(timeout=10)
            return fingerprint(transport.get_remote_server_key())
    except (OSError, paramiko.SSHException):
        raise ValueError('VPS SSH xizmatiga ulanib bo‘lmadi.') from None


def pack(entries):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as archive:
        for name, content in entries.items():
            info = tarfile.TarInfo(name)
            info.mode = 0o600
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return data.getvalue()


def deploy(args, update):
    import paramiko
    host, port = host_details(args)
    user, password = args.get('user', ''), args.get('password', '')
    if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_.-]{0,63}', user) or not 1 <= len(password) <= 300:
        raise ValueError('VPS foydalanuvchi nomi va SSH parolini kiriting.')
    bot, token = record(), os.environ.get('TELEGRAM_BOT_TOKEN')
    if not bot.get('chat_id') or not token:
        raise ValueError('Avval Telegram botni o‘zingizga bog‘lang.')
    if CONFIG.get('hermes_provider') == 'anthropic' and os.environ.get('ANTHROPIC_API_KEY'):
        secret = 'ANTHROPIC_API_KEY'
        provider, model = 'anthropic', CONFIG['hermes_model']
    elif os.environ.get('OPENROUTER_API_KEY'):
        secret = 'OPENROUTER_API_KEY'
        provider, model = 'openrouter', CONFIG.get('desktop_router_model', 'openrouter/auto')
    else:
        raise ValueError('VPS uchun OpenRouter yoki Claude API kaliti kerak.')
    project = Path(__file__).resolve().parents[2]
    config = {'hermes_provider':provider, 'hermes_model':model, 'ai_connected':True, 'anthropic_api_enabled':provider=='anthropic',
              'setup_completed':True, 'timezone':CONFIG['timezone'], 'learning_enabled':False}
    release = {name:(project/name).read_bytes() for name in (
        'Dockerfile', 'README.md', 'pyproject.toml', 'uv.lock', 'scripts/coolify-entrypoint.sh')}
    release['compose.yaml'] = COMPOSE.encode()
    release.update({file.relative_to(project).as_posix():file.read_bytes() for file in (project/'src').rglob('*')
                    if file.is_file() and '__pycache__' not in file.parts})
    keys = {'TELEGRAM_BOT_TOKEN': token, secret: os.environ[secret]}
    if args.get('media_analysis') is True and os.environ.get('GEMINI_API_KEY'):
        keys['GEMINI_API_KEY'] = os.environ['GEMINI_API_KEY']
        config['transcription_model'] = CONFIG['transcription_model']
    env = ''.join(key + '=' + json.dumps(value) + '\n' for key, value in keys.items())
    settings = pack({'.env':env.encode(),
                     'config.json':json.dumps(config).encode(), 'telegram-bot.json':json.dumps(bot).encode()})
    try:
        with FileLock(str(STATE/'telegram-bot.lock'), timeout=0), \
             socket.create_connection((host, port), timeout=9) as sock, paramiko.Transport(sock) as transport:
            transport.start_client(timeout=10)
            if not secrets_match(fingerprint(transport.get_remote_server_key()), args.get('fingerprint')):
                raise ValueError('VPS fingerprint tasdiqlanmadi. Server panelidagi qiymat bilan solishtiring.')
            transport.auth_password(user, password, fallback=False)

            def run(command, payload=None, timeout=30):
                with transport.open_session(timeout=12) as channel:
                    channel.settimeout(timeout)
                    channel.set_combine_stderr(True)
                    channel.exec_command(command)
                    if payload is not None:
                        channel.sendall(payload)
                    channel.shutdown_write()
                    with channel.makefile('rb') as stream:
                        output = b''
                        while part := stream.read(4096):
                            output = (output + part)[-1200:]
                    return channel.recv_exit_status(), output

            if run('docker info >/dev/null 2>&1 && docker compose version >/dev/null 2>&1')[0]:
                raise ValueError('VPS foydalanuvchisida Docker va Docker Compose ishlashi kerak.')
            update('Fayllar VPS’ga yuborilmoqda…')
            if run('umask 077; mkdir -p "$HOME/' + FOLDER + '" && ' + PREFIX + 'tar xzf -', pack(release))[0]:
                raise ValueError('VPS’ga ilova fayllari yozilmadi.')
            update('VPS’da Yordamchi tayyorlanmoqda. Birinchi o‘rnatish bir necha daqiqa olishi mumkin.')
            if run(PREFIX + 'docker compose build', timeout=720)[0]:
                raise ValueError('VPS’da Docker image yig‘ilmadi. Serverda internet va disk joyini tekshiring.')
            seed = """umask 077
cd "$HPA_HOME"
mkdir -p data
tmp=$(mktemp -d)
trap 'rm -f "$tmp/.env" "$tmp/config.json" "$tmp/telegram-bot.json"; rmdir "$tmp"' EXIT
tar xzf - -C "$tmp"
if [ -f data/telegram-bot.json ]; then
    python -c 'import json,sys; a,b=[json.load(open(x)) for x in sys.argv[1:]]; assert a["bot_id"] == b["bot_id"] and a["chat_id"] == b["chat_id"]' data/telegram-bot.json "$tmp/telegram-bot.json"
else
    mv "$tmp/telegram-bot.json" data/telegram-bot.json
fi
mv "$tmp/.env" .env
mv "$tmp/config.json" config.json
"""
            import shlex
            if run(PREFIX + 'docker compose run --rm -T --entrypoint sh bot -ec ' + shlex.quote(seed), settings, 90)[0]:
                raise ValueError('VPS bot sozlamalarini qabul qilmadi. Oldingi bot boshqa hisobga tegishli bo‘lishi mumkin.')
            if run(PREFIX + 'docker compose up -d --force-recreate bot && sleep 3 && '
                   'test -n "$(docker compose ps --status running -q bot)"', timeout=90)[0]:
                raise ValueError('VPS’da bot ishga tushmadi.')
            save_config({'desktop_bot_on_vps': host})
    except Timeout:
        raise ValueError('Mahalliy bot ishlayapti. Uni to‘xtatib VPS’ni ulang.') from None
    except paramiko.AuthenticationException:
        raise ValueError('VPS SSH login yoki parolini tekshiring.') from None
    except (OSError, paramiko.SSHException):
        raise ValueError('VPS bilan SSH aloqasi uzildi yoki vaqt tugadi.') from None
    return {'host': host}


def secrets_match(actual, expected):
    import hmac
    return isinstance(expected, str) and hmac.compare_digest(actual, expected.strip())
