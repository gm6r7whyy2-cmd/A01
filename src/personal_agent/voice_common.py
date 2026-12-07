"""Portable instance paths and configuration, kept outside the source tree."""
import json
import os
import re
import shutil
from pathlib import Path

from dotenv import load_dotenv
from platformdirs import user_data_path

_default_home=(Path(os.environ['LOCALAPPDATA'])/'HermesPersonalAgent' if os.name=='nt' and os.environ.get('LOCALAPPDATA')
               else user_data_path("HermesPersonalAgent", appauthor=False))
APP_HOME = Path(os.environ.get("HPA_HOME") or _default_home).expanduser().resolve()
STATE = APP_HOME / "data"
ROOT = APP_HOME / "workspace"
for directory in (APP_HOME, STATE, ROOT):
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
load_dotenv(APP_HOME / ".env")


def configured_secret(name):
    from dotenv import dotenv_values

    # Local background services also see keys saved after they started.
    return dotenv_values(APP_HOME / '.env', interpolate=False).get(name) or os.environ.get(name)


LIVE_VOICE_LANGUAGE = (
    "Sen A01 ovozli yordamchisisan. Har bir yangi suhbatni tabiiy o‘zbek tilida boshla. "
    "Odatda salomlashish, savollar, aniqlashtirishlar va vosita natijalarini o‘zbekcha ayt. "
    "Faqat suhbatdosh javobni yoki suhbatni aniq boshqa tilda so‘rasa, o‘sha tilga o‘t. "
    "Suhbatdoshning boshqa tilda gapirishi, aralash nutqi yoki chet tilidagi atamalar tilni o‘zgartirmaydi. "
    "Ekran, hujjat, chat tarixi va vosita natijalaridagi tilga ergashma. "
    "Bir martalik tarjima yoki boshqa tildagi javobdan keyin o‘zbekchaga qayt. "
    "Agar suhbatni boshqa tilda davom ettirishni so‘rasa, shu seansda tanlangan tilni saqla. "
    "Til so‘rovi yoki audio noaniq bo‘lsa, o‘zbekcha aniqlashtir. "
)


GEMINI_LIVE_DEFAULT = 'gemini-3.1-flash-live-preview'


def gemini_live_model(model):
    # The 3.8 base model can stall on streamed audio after detecting activity.
    return GEMINI_LIVE_DEFAULT if model.removeprefix('models/') == 'gemini-3.8-live' else model


DEFAULTS = {
    "owner_name": "Owner", "owner_username": "", "owner_id": None, "owner_style": "",
    "agent_username": "", "agent_id": None, "timezone": "Asia/Tashkent", "language": "uz",
    "introduction": "", "personal_context": "",
    "model": GEMINI_LIVE_DEFAULT, "voice": "Rasalgethi", "transcription_model": "gemini-3.8-flash",
    "voice_provider": "gemini", "openai_live_model": "gpt-live-1", "openai_live_voice": "marin", "openai_env_file": "",
    "openai_live_max_minutes": 3,
    "tts_model": "gemini-3.8-flash-tts", "voice_note_replies": True,
    "chat_speech_provider": "gemini", "chat_tts_voice": "",
    "router_stt_model": "openai/whisper-large-v3-turbo", "router_tts_model": "google/gemini-3.8-flash-tts",
    "router_tts_voice": "Rasalgethi", "router_tts_format": "wav", "router_live_model": "openrouter/auto",
    "control_port": 18796, "max_call_minutes": 30, "hermes_timeout_seconds": 300,
    "hermes_model": "gpt-6.1-terra", "hermes_provider": "openai-codex", "hermes_bin": "", "hermes_home": "",
    "inbox_enabled": False, "important_keywords": "muhim,shoshilinch,urgent,tezkor",
    "live_voice_enabled": True,
    "semantic_enabled": True,
    "embedding_model": "intfloat/multilingual-e5-small",
    "memory_context_chars": 10000, "session_max_turns": 20, "session_max_hours": 12,
    "learning_enabled": True, "learning_interval_seconds": 30, "learning_max_attempts": 3,
    "max_document_mb": 100, "max_document_chars": 2000000, "missed_call_grace_seconds": 300,
}
CONFIG_PATH = APP_HOME / "config.json"
CONFIG = {**DEFAULTS, **(json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {})}
_legacy_hermes = Path(os.environ.get("LOCALAPPDATA",Path.home()))/'hermes' if os.name=='nt' else Path.home()/'.hermes'
HERMES_HOME = Path(CONFIG['hermes_home'] or os.environ.get('HERMES_HOME') or
    (_legacy_hermes if CONFIG_PATH.exists() and 'setup_completed' not in json.loads(CONFIG_PATH.read_text(encoding='utf-8')) else APP_HOME/'hermes-profile')).expanduser().resolve()


def hermes_candidates():
    binary = "hermes.exe" if os.name == "nt" else "hermes"
    if override := os.environ.get("HERMES_BIN"):
        return {Path(override).expanduser().absolute(): None}
    paths = [CONFIG["hermes_bin"], HERMES_HOME / "bin" / binary,
             shutil.which("hermes"), _legacy_hermes / "bin" / binary, Path.home() / ".local/bin" / binary]
    return dict.fromkeys(Path(path).expanduser().absolute() for path in paths if path)


def find_hermes():
    candidates = hermes_candidates()
    if os.environ.get("HERMES_BIN"):
        return next(iter(candidates))
    return next((path for path in candidates if path.is_file()),
                HERMES_HOME / "bin" / ("hermes.exe" if os.name == "nt" else "hermes"))


def instance_environment(home=APP_HOME):
    return dict(os.environ, HPA_HOME=str(home), PYTHONPATH=str(Path(__file__).resolve().parents[1]),
                PYTHONIOENCODING='utf-8', PYTHONUTF8='1')


def hermes_environment():
    env = dict(os.environ, HERMES_HOME=str(HERMES_HOME), PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    for name in ('PYTHONHOME', 'PYTHONPATH', 'UV_PROJECT_ENVIRONMENT', 'VIRTUAL_ENV'):
        env.pop(name, None)
    if bot_only():
        from dotenv import dotenv_values
        # Packaged bot deployments keep the token in A01's private .env.
        # A01 CLI tools can still read that file without exporting it to Hermes.
        if dotenv_values(APP_HOME / '.env', interpolate=False).get('TELEGRAM_BOT_TOKEN'):
            env.pop('TELEGRAM_BOT_TOKEN', None)
    return env


BOT_CALL_GUIDANCE = ('Ovozli qo‘ng‘iroq uchun Windows yoki macOS’dagi A01 ilovasida Telegram akkauntingizni '
                     'ulang va qo‘ng‘iroqni ilovadan boshlang.')


def bot_only():
    return os.environ.get('A01_BOT_ONLY') == '1'


HERMES = find_hermes()


def save_config(values):
    from filelock import FileLock
    import tempfile
    # A browser and Telegram service may save unrelated settings concurrently.
    with FileLock(str(CONFIG_PATH) + '.lock', timeout=10):
        disk = json.loads(CONFIG_PATH.read_text(encoding='utf-8')) if CONFIG_PATH.exists() else {'hermes_home':str(HERMES_HOME),'setup_completed':False}
        merged = {**DEFAULTS, **disk, **values}
        fd, name = tempfile.mkstemp(prefix='.config-', dir=CONFIG_PATH.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(merged, stream, ensure_ascii=False, indent=2)
                stream.flush(); os.fsync(stream.fileno())
            os.replace(name, CONFIG_PATH)
        finally:
            if os.path.exists(name): os.unlink(name)
        CONFIG.update(merged)


TELEGRAM_SETUP_MESSAGES = {
    'telegram_credentials': 'Telegram API ID va API Hash saqlanmagan yoki yaroqsiz. Telegram akkaunt sozlamasini oching.',
    'telegram_session': 'Telegram sessiyasi topilmadi yoki muddati tugagan. Telegram akkauntini qayta ulang.',
    'telegram_identity': 'Telegram sessiyasi sozlangan akkauntga mos kelmadi. Telegram akkauntini tekshiring.',
}


class TelegramSetupError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(TELEGRAM_SETUP_MESSAGES[code])


def telegram_api_credentials(api_id, api_hash):
    app_id = str(api_id)
    if (not re.fullmatch(r'[0-9]{1,10}', app_id) or not 1 <= int(app_id) < 2**31
            or not isinstance(api_hash, str) or not re.fullmatch(r'[a-fA-F0-9]{32}', api_hash)):
        raise TelegramSetupError('telegram_credentials')
    return {'api_id': int(app_id), 'api_hash': api_hash}


def credentials(state_dir=None):
    state_dir = STATE if state_dir is None else state_dir
    try:
        data = json.loads((state_dir / 'telegram.json').read_text(encoding='utf-8'))
        return data | telegram_api_credentials(data['api_id'], data['api_hash'])
    except (OSError, ValueError, TypeError, KeyError):
        raise TelegramSetupError('telegram_credentials') from None


def require_telegram_setup(state_dir=None):
    state_dir = STATE if state_dir is None else state_dir
    credentials(state_dir)
    if not (state_dir / 'telegram.session').is_file():
        raise TelegramSetupError('telegram_session')


def telegram_client():
    from . import __version__
    from telethon import TelegramClient
    c = credentials()
    return TelegramClient(str(STATE / "telegram"), int(c["api_id"]), c["api_hash"],
        device_model="Hermes Personal Agent", system_version=os.name, app_version=__version__,
        flood_sleep_threshold=0)


def control(action="status", data=None):
    import urllib.request
    token = (STATE / "control-token").read_text(encoding="utf-8").strip()
    req = urllib.request.Request(f"http://127.0.0.1:{CONFIG['control_port']}/{action}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        data=json.dumps(data).encode() if data is not None else None,
        method="GET" if action == "status" else "POST")
    timeout = 240 if action == "agent" and data and data.get("op") == "send-voice" else 45
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)
