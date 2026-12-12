import json
import subprocess
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from config import settings as settings_module
from config.settings import AppSettings, RuntimeTuning
from core.models.revival import DirectorArcOption, DirectorArcOptions, RevivalTrustReport
from webapp.app import create_app
from webapp.manager import WebRunManager
from webapp.models import (
    WebRunRequest,
    WebRuntimeApiOverride,
    WebRuntimeConnectionTestRequest,
)


def test_desktop_dotenv_sets_local_model_routes(tmp_path, monkeypatch):
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "RUNTIME_API_BASE_URL=http://127.0.0.1:11434/v1\n"
        "TAIJIAN_REASONING_EFFORT=\n"
        "TAIJIAN_PLOT_MODEL=openai/my-local-model\n"
        "TAIJIAN_DRAFT_MODEL=openai/my-local-model\n"
        "TAIJIAN_STYLE_MODEL=openai/my-local-model\n"
        "TAIJIAN_QUALITY_MODEL=openai/my-local-model\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings_module, "DOTENV_PATH", dotenv)
    for name in ("TAIJIAN_DRAFT_MODEL", "TAIJIAN_STYLE_MODEL", "TAIJIAN_QUALITY_MODEL", "RUNTIME_API_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TAIJIAN_PLOT_MODEL", "openai/process-override")
    settings = settings_module.get_settings.__wrapped__()
    assert settings.runtime_api_base_url == "http://127.0.0.1:11434/v1"
    assert settings.models.plot_model == "openai/process-override"
    assert settings.models.draft_model == settings.models.style_model == settings.models.quality_model == "openai/my-local-model"


@pytest.mark.asyncio
@pytest.mark.parametrize("model", ["local-test", "gpt-6.1-terra"])
async def test_local_connection_reaches_loopback_without_deployment_credentials(tmp_path, model):
    received = []

    class LocalModel(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, self.headers.get("Authorization"), payload["model"]))
            body = json.dumps({
                "id": "local-test", "object": "chat.completion", "created": 1, "model": payload["model"],
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "连接成功"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), LocalModel) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            manager = WebRunManager(AppSettings(
                web_runs_dir=tmp_path, OPENAI_API_KEY="cloud-key",
                runtime_api_base_url="https://configured.example/v1", runtime_api_key="configured-key",
                runtime_wire_api="chat", TAIJIAN_REASONING_EFFORT=None,
                tuning=RuntimeTuning(llm_request_timeout_seconds=5, llm_retry_attempts=1),
            ))
            result = await manager.test_runtime_connection(WebRuntimeConnectionTestRequest(
                api_base_url=f"http://127.0.0.1:{server.server_port}/v1", model=f"openai/{model}",
            ))
        finally:
            server.shutdown()
            thread.join()
    assert result.response_preview == "连接成功"
    assert received == [("/v1/chat/completions", "Bearer not-required", model)]


def test_director_selection_and_revision_keep_the_analysis_connection(tmp_path, monkeypatch):
    settings = AppSettings(web_runs_dir=tmp_path, sessions_dir=tmp_path, TAIJIAN_WEB_PASSWORD=None)
    manager = WebRunManager(settings)
    routes = []

    def capture_route(run_id, settings, revision_notes=None):
        routes.append((settings.runtime_api_base_url, settings.runtime_api_key, settings.runtime_wire_api))

    monkeypatch.setattr(manager, "_schedule_revival_analysis", capture_route)
    monkeypatch.setattr(manager, "_schedule_revival_generation", capture_route)
    endpoint = "http://127.0.0.1:11434/v1"
    job = manager.start_revival_analysis_run(
        input_path=tmp_path / "novel.txt", input_filename="novel.txt",
        request=WebRunRequest(session_name="my-novel"),
        runtime_api_override=WebRuntimeApiOverride(api_base_url=endpoint, api_key="session-only"),
    )
    now = datetime.now(timezone.utc)
    session = tmp_path / job.session_name
    session.mkdir()
    (session / "arc_options.json").write_text(DirectorArcOptions(
        generated_at=now, options=[DirectorArcOption(id=str(i), title=f"走向{i}") for i in range(3)],
    ).model_dump_json(), encoding="utf-8")
    manager._update_run(job.id, status="awaiting_arc_selection")
    selection = {"selected_option_id": "0"}
    connection = {"api_base_url": endpoint, "api_key": "session-only"}
    arc_url = f"/api/revival/runs/{job.id}/arc-selection"
    revision_url = f"/api/revival/runs/{job.id}/trust-report/revision-run"
    stranger = TestClient(create_app(settings, manager))
    assert stranger.post(arc_url, json=selection).status_code == 403
    assert stranger.post(arc_url, json={
        **selection, "runtime_connection": {**connection, "api_key": "different-key"},
    }).status_code == 403
    assert len(routes) == 1
    stored = (tmp_path / f"{job.id}.json").read_text(encoding="utf-8")
    verification_value = json.loads(stored)["temporary_connection_digest"]
    assert endpoint not in stored and "session-only" not in stored
    for path in ("/api/runs", f"/api/runs/{job.id}"):
        public = stranger.get(path)
        assert public.status_code == 200
        assert "session-only" not in public.text and endpoint not in public.text
        assert verification_value not in public.text and "temporary_connection_digest" not in public.text

    reloaded = WebRunManager(settings)
    monkeypatch.setattr(reloaded, "_schedule_revival_generation", capture_route)
    app = create_app(settings, reloaded)
    owner = TestClient(app)
    stranger = TestClient(app)
    assert owner.get(f"/api/runs/{job.id}").json()["requires_runtime_connection"]
    assert owner.post(arc_url, json={
        **selection, "runtime_connection": {**connection, "api_base_url": "https://other.example"},
    }).status_code == 403
    assert not (session / "selected_arc.json").exists()
    assert owner.post(arc_url, json={**selection, "runtime_connection": connection}).json()["status"] == "generating"
    reloaded._update_run(job.id, status="completed", trust_report=RevivalTrustReport(status="pass", generated_at=now))
    revision = {"revision_notes": ["重写末句。"]}
    assert stranger.post(revision_url, json=revision).status_code == 403
    assert len(routes) == 2 and reloaded.get_run(job.id).status == "completed"
    assert owner.post(revision_url, json={**revision, "runtime_connection": connection}).json()["status"] == "generating"
    assert routes == [(endpoint, "session-only", "chat")] * 3


def test_restart_recognizes_interruption_without_stopping_another_live_job(tmp_path, monkeypatch):
    settings = AppSettings(web_runs_dir=tmp_path)
    manager = WebRunManager(settings)
    monkeypatch.setattr(manager, "_schedule_revival_analysis", lambda *_: None)
    job = manager.start_revival_analysis_run(
        input_path=tmp_path / "novel.txt", input_filename="novel.txt", request=WebRunRequest(),
    )
    assert WebRunManager(settings).get_run(job.id).status == "queued"
    with subprocess.Popen([sys.executable, "-c", "pass"]) as previous:
        previous.wait()
    manager._update_run(job.id, owner_pid=previous.pid, status="generating")
    recovered = WebRunManager(settings).get_run(job.id)
    assert recovered.status == "failed" and recovered.progress.message == "运行已中断"
