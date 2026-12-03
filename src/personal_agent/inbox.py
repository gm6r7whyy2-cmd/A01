"""Incrementally index inboxes and document folders selected by the owner."""
import asyncio
import json
import os
import time
from pathlib import Path

from filelock import FileLock

from .voice_common import APP_HOME

DOCUMENTS = {'.txt','.md','.csv','.tsv','.pdf','.docx','.pptx','.xlsx','.html','.htm'}


def folders():
    path = APP_HOME / 'memory-folders.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else []


def edit_folder(value, remove=False):
    from .setup_wizard import private_json
    root = Path(value).expanduser().resolve(strict=not remove)
    if not remove and (not root.is_dir() or root in (Path(root.anchor), Path.home()) or
                       root == APP_HOME or root in APP_HOME.parents or APP_HOME in root.parents):
        raise ValueError('Hujjatlar saqlanadigan alohida papkani tanlang.')
    with FileLock(str(APP_HOME/'memory-folders.lock')):
        existing = [Path(p) for p in folders()]
        if remove:
            existing = [p for p in existing if p != root]
        elif root not in existing:
            existing.append(root)
        result = list(map(str,existing))
        private_json(APP_HOME/'memory-folders.json',result)
    return result


def scan(knowledge,limit=40):
    from .media_knowledge import MEDIA_TYPES, import_path
    roots = [(APP_HOME/'inbox').resolve(), (knowledge.path/'inbox').resolve()]
    for root in roots:
        root.mkdir(exist_ok=True)
    chosen = {Path(p) for p in folders()}
    observations = knowledge.observations()
    results = []
    for root in dict.fromkeys([*roots,*sorted(chosen)]):
        if not root.is_dir() or root.resolve() != root:
            continue
        for directory, dirs, files in os.walk(root):
            parent = Path(directory)
            dirs[:] = sorted(n for n in dirs if not n.startswith('.') and n not in ('node_modules','__pycache__')
                             and (parent/n).resolve() == parent/n)
            for name in sorted(files):
                if len(results) >= limit:
                    return results
                source = parent/name
                if name.startswith('.') or source.is_symlink() or source.resolve() != source:
                    continue
                if root in chosen and source.suffix.lower() not in DOCUMENTS | MEDIA_TYPES.keys():
                    continue
                try:
                    if not source.is_file():
                        continue
                    stat = source.stat()
                except OSError:
                    continue
                if time.time()-stat.st_mtime < 2:
                    continue
                previous = observations.get(str(source),{})
                if previous.get('mtime')==stat.st_mtime and previous.get('size')==stat.st_size and (
                        previous.get('status')=='indexed' or previous.get('retry_at',0)>time.time()):
                    continue
                try:
                    if source.suffix.lower() in MEDIA_TYPES:
                        result = asyncio.run(import_path(source))
                    else:
                        result = knowledge.ingest(source)
                    status,error = 'indexed',None
                except Exception as exc:
                    result,status,error = {},'needs_attention',str(exc)[:300]
                row = dict(path=str(source),mtime=stat.st_mtime,size=stat.st_size,status=status,error=error)
                if error:
                    row['retry_at'] = time.time()+3600
                knowledge.observe(str(source),row)
                results.append({**row,**result})
    return results
