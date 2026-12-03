"""Local workspaces explicitly selected by the owner."""

import json
import os
import uuid
from pathlib import Path

from filelock import FileLock

from .setup_wizard import private_json
from .voice_common import APP_HOME


def all_projects():
    path = APP_HOME / "projects.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save_project(data):
    raw = str(data.get("path", "")).strip()
    if not raw or not Path(raw).expanduser().is_absolute():
        raise ValueError("Loyiha papkasining to‘liq manzilini kiriting.")
    folder = Path(raw).expanduser().resolve(strict=True)
    if (
        not folder.is_dir()
        or folder == Path(folder.anchor)
        or folder == Path.home()
        or folder == APP_HOME
        or folder in APP_HOME.parents
        or APP_HOME in folder.parents
    ):
        raise ValueError("Loyiha uchun alohida papka tanlang.")
    context = str(data.get("context", "")).strip()
    instructions = str(data.get("instructions", "")).strip()
    if max(len(context), len(instructions)) > 16000:
        raise ValueError("Kontekst va ko‘rsatma 16 000 belgigacha bo‘lishi mumkin.")
    with FileLock(str(APP_HOME / "projects.lock")):
        rows = all_projects()
        row = next((r for r in rows if Path(r["path"]) == folder), None)
        if row is None:
            row = dict(id=uuid.uuid4().hex)
            rows.append(row)
        row.update(
            name=folder.name,
            path=str(folder),
            context=context,
            instructions=instructions,
        )
        private_json(APP_HOME / "projects.json", rows)
        return row


def lookup(identity):
    for row in all_projects():
        if row["id"] == identity:
            if (
                not Path(row["path"]).is_dir()
                or str(Path(row["path"]).resolve()) != row["path"]
            ):
                raise ValueError("Loyiha papkasiga ulanishni tekshiring.")
            return row
    raise ValueError("Loyiha topilmadi.")


async def work(identity, text):
    from .hermes_tasks import run_task

    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 8000:
        raise ValueError("Loyiha vazifasini kiriting.")
    project = lookup(identity)
    return await run_task(text, session_key="project-" + identity, project=project)


def claude(project_id=None):
    import shutil
    import subprocess

    executable = shutil.which("claude.exe" if os.name == "nt" else "claude")
    if not executable:
        native = (
            Path.home() / ".local/bin" / ("claude.exe" if os.name == "nt" else "claude")
        )
        if native.is_file():
            executable = str(native)
        else:
            import webbrowser

            webbrowser.open("https://code.claude.com/docs/en/setup")
            return {
                "opened": False,
                "message": "Claude Code o‘rnatish sahifasi ochildi. O‘rnatgach, yana bosing.",
            }
    cwd = lookup(project_id)["path"] if project_id else str(Path.home())
    if os.name == "nt":
        subprocess.Popen(
            [executable], cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE
        )
    elif os.sys.platform == "darwin":
        import shlex

        command = "cd " + shlex.quote(cwd) + " && exec " + shlex.quote(executable)
        subprocess.run(
            [
                "osascript",
                "-e",
                "on run argv",
                "-e",
                'tell application "Terminal" to do script (item 1 of argv)',
                "-e",
                "end run",
                command,
            ],
            check=True,
        )
    else:
        raise ValueError("Claude Code’ni loyiha papkasida oching.")
    return {"opened": True}
