"""Local publication gate. Reports locations/categories, never secret values.

Use --history for reachable Git objects, --private-root to compare known local
credentials without printing them. A clean scan is evidence, not a guarantee.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

SKIP = {'.git', '.venv', '.validation', '.private-local', '.deployment', '.transfer',
        '.state', '__pycache__', 'dist', '.pytest_cache', '.ruff_cache'}
RULES = {
    'provider-key': r'\b(?:AIza[\w-]{30,}|sk-(?:proj-)?[\w-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})',
    'telegram-token': r'\b\d{8,12}:[A-Za-z0-9_-]{30,}',
    'private-key': r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    'phone': r'(?<!\w)\+998[\s-]*\d{2}[\s-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}\b',
    'credential-assignment': r'''(?i)["']?(?:api_hash|access_token|refresh_token|password)["']?\s*[:=]\s*["'][A-Za-z0-9_./+\-=]{20,}["']''',
}
SENSITIVE_NAMES = {'telegram.json', 'auth.json', 'auth.lock', 'control-token', 'config.json', 'voice_config.json',
                   'phone-link.json', 'telegram-remote.json', '.env', 'cookies', 'login data'}
SESSION_FIELDS = {'access_token', 'refresh_token', 'id_token', 'session_token', 'api_key'}

def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL)

def known_values(roots):
    values = set()
    fields = {'api_hash', 'api_id', 'phone', 'owner_id', 'agent_id', 'owner_username', 'agent_username'}
    for root in roots:
        root = Path(root)
        values.update(known_session_values(root))
        for file in [root/'.env', root/'config.json', root/'voice_config.json', root/'data/telegram.json', root/'.state/telegram.json', root/'.state/telegram-credentials.json']:
            if not file.is_file(): continue
            raw = file.read_text(encoding='utf-8')
            if file.suffix == '.json':
                try:
                    for key, value in json.loads(raw).items():
                        if key in fields and value and len(str(value)) >= 5: values.add(str(value))
                except ValueError: pass
            else:
                for line in raw.splitlines():
                    if '=' in line and not line.lstrip().startswith('#'):
                        value=line.split('=', 1)[1].strip().strip('"\'')
                        if len(value) >= 12: values.add(value)
    return values

def known_session_values(root):
    """Collect credential values for local comparisons only, never for a report."""
    values = set()

    def collect(node):
        if isinstance(node, list):
            for item in node:
                collect(item)
        elif isinstance(node, dict):
            for key, item in node.items():
                if key.casefold() in SESSION_FIELDS and isinstance(item, str) and len(item) >= 20:
                    values.add(item)
                elif isinstance(item, (dict, list)):
                    collect(item)

    for path in (root / 'auth.json', root / 'hermes-profile/auth.json'):
        try:
            collect(json.loads(path.read_text(encoding='utf-8-sig')))
        except (OSError, ValueError):
            continue
    return values

def inspect(data, location, known=()):
    text = data.decode('utf-8', errors='replace')
    findings=[]
    for label, pattern in RULES.items():
        for match in re.finditer(pattern, text):
            findings.append({'path': location, 'line': text.count('\n', 0, match.start())+1, 'kind': label})
    for value in known:
        if value.casefold() in text.casefold(): findings.append({'path': location, 'kind': 'known-private-value'})
    return findings

def private_file(path):
    name = path.name.casefold()
    return (name in SENSITIVE_NAMES or name.startswith(('auth.json.', 'auth.json-')) or '.session' in name
            or path.suffix.casefold() in {'.key', '.pem', '.p12', '.pfx', '.db', '.sqlite', '.sqlite3', '.log'}
            or (name.startswith('.env.') and name != '.env.example'))


def candidates(root):
    if (root / '.git').exists():
        raw = git(root, 'ls-files', '-z', '--cached', '--others', '--exclude-standard')
        names = (root / name for name in raw.decode('utf-8').split('\0') if name)
        return sorted({path for path in names if path.is_file() or path.is_symlink()})
    paths = []
    for directory, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name not in SKIP and not name.endswith('.egg-info')]
        paths.extend(Path(directory) / name for name in names)
    return sorted(paths)


def inspect_path(path, root, known=()):
    relative = path.relative_to(root)
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if root in parent.parents):
        return [{'path':str(relative),'kind':'symlink'}]
    if private_file(path):
        return [{'path':str(relative),'kind':'private-file'}]
    return inspect(path.read_bytes(), str(relative), known)


def scan(root, history=False, known=()):
    root=Path(root).resolve(); findings=[]; count=0
    if history:
        for line in git(root, 'rev-list', '--objects', '--all').decode().splitlines():
            oid, _, path=line.partition(' ')
            if not path or git(root, 'cat-file', '-t', oid).strip() != b'blob': continue
            count+=1; findings+=inspect(git(root, 'cat-file', 'blob', oid), oid[:12]+':'+path, known)
            if private_file(Path(path)):
                findings.append({'path': oid[:12]+':'+path, 'kind':'private-file'})
    else:
        for file in candidates(root):
            count += 1
            findings += inspect_path(file, root, known)
    return {'files_checked':count,'findings':findings,'ok':not findings}

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--root',default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument('--history',action='store_true'); parser.add_argument('--private-root',action='append',default=[])
    args=parser.parse_args(); result=scan(args.root,args.history,known_values(args.private_root))
    print(json.dumps(result,indent=2)); raise SystemExit(0 if result['ok'] else 1)
