import json
from unittest.mock import AsyncMock, Mock

import pytest
from aiohttp.test_utils import TestClient, TestServer

from hermes_personal_agent import hermes_tasks, hindsight_memory, mobile_link, projects
from hermes_personal_agent.knowledge import Knowledge


def test_semantic_recall_excludes_forgotten_and_replaced_sources(tmp_path, monkeypatch):
    vault = Knowledge(data_root=tmp_path)
    uri = "file:parcel"
    first = vault.add_text(
        "Parcel", "Blue parcel arrives Friday.", uri=uri, kind="file", trust="owner"
    )["source_id"]
    latest = vault.add_text(
        "Parcel", "Blue parcel arrives Sunday.", uri=uri, kind="file", trust="owner"
    )["source_id"]
    hits = [
        {"document_id": first, "text": "Blue parcel arrives Friday."},
        {"document_id": latest, "text": "Blue parcel arrives Sunday."},
    ]
    monkeypatch.setattr(hindsight_memory, "recall", lambda *_: hits)
    question = "Yuk qachon yetib keladi?"
    assert [r["source_id"] for r in vault.search(question)["results"]] == [latest]
    vault.forget(latest)
    assert vault.search(question)["results"] == []


async def test_project_uses_persisted_directory_and_context(monkeypatch, tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    folder = tmp_path / "project"
    folder.mkdir()
    monkeypatch.setattr(projects, "APP_HOME", profile)
    with pytest.raises(ValueError):
        projects.save_project({"path": str(profile)})
    item = projects.save_project(
        {
            "path": str(folder),
            "context": "Travel planning",
            "instructions": "Use Markdown",
        }
    )
    updated = projects.save_project(
        {
            "path": str(folder),
            "context": "Travel planning",
            "instructions": "Keep citations",
        }
    )
    assert item["id"] == updated["id"] and len(projects.all_projects()) == 1
    monkeypatch.setattr(hermes_tasks, "session_record", lambda _: None)
    monkeypatch.setattr("hermes_personal_agent.onboarding.install_skill", lambda: None)
    vault = Mock()
    vault.context.return_value = ""
    vault.add_text.return_value = {"source_id": "test"}
    monkeypatch.setattr(hermes_tasks, "knowledge", lambda: vault)
    monkeypatch.setitem(hermes_tasks.CONFIG, "hermes_provider", "openai-codex")
    process = Mock(returncode=0)
    process.communicate = AsyncMock(
        return_value=(json.dumps({"type": "result", "text": "Done"}).encode(), b"")
    )
    spawn = AsyncMock(return_value=process)
    monkeypatch.setattr(hermes_tasks.asyncio, "create_subprocess_exec", spawn)
    result = await projects.work(item["id"], "Summarize files.")
    assert result["ok"]
    assert spawn.await_args.kwargs["cwd"] == str(folder)
    assert spawn.await_args.kwargs["env"]["TERMINAL_CWD"] == str(folder)
    prompt = process.communicate.await_args.args[0].decode()
    assert "Travel planning" in prompt and "Keep citations" in prompt


async def test_phone_link_authentication_and_shared_vault(tmp_path, monkeypatch):
    vault = Knowledge(data_root=tmp_path)
    vault.add_text("Budget", "Budget is 35 units.")
    monkeypatch.setattr(hermes_tasks, "knowledge", lambda: vault)
    async with TestClient(TestServer(mobile_link.app_for("test-code"))) as client:
        assert (
            await client.post("/phone/search", json={"text": "Budget"})
        ).status == 401
        headers = {"Authorization": "Bearer test-code"}
        assert (
            await client.post("/phone/search", headers=headers, json=[])
        ).status == 400
        reply = await client.post(
            "/phone/search", headers=headers, json={"text": "Budget"}
        )
        assert reply.status == 200 and "35 units" in (await reply.json())["text"]
