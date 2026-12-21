from __future__ import annotations

import base64
import html
import re
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from config.settings import AppSettings, get_settings
from webapp.errors import ApiError, register_error_handlers
from webapp.manager import WebRunManager
from core.media.visual_engine import DirectorStoryboardPack
from core.models.revival import DirectorIntentTranslation
from core.models.story_tree import StoryTree, VisualBible
from webapp.models import (
    PublishStatusResponse,
    PublishWorkRequest,
    ReaderExploreRequest,
    ReaderExploreResponse,
    ReaderWorkDetail,
    ReaderWorkSummary,
    WebDirectorPlan,
    WebDirectorPlanUpdate,
    WebArcSelectionRequest,
    WebBlindChallengeRatingRequest,
    WebExampleDetail,
    WebExampleSummary,
    WebBenchmarkDetail,
    WebBenchmarkSummary,
    WebPublicShowcase,
    WebRuntimeApiOverride,
    WebRuntimeConnectionTestRequest,
    WebRuntimeConnectionTestResult,
    WebRuntimeConfig,
    WebRunDetail,
    WebRunRequest,
    WebRunSourceText,
    WebRunSummary,
    WebStoryNodeBeatsRequest,
    WebStoryNodeMediaRequest,
    WebStoryNodeTextUpdateRequest,
    WebStoryTreeActivateRequest,
    WebStoryTreeBranchRequest,
    WebStoryTreeChoicesRequest,
    WebStoryTreeExport,
    WebStoryTreeFreeActionRequest,
    WebTheaterBookshelfItem,
    WebTrustRevisionNotesUpdate,
)

_AUTH_EXEMPT_PATHS = frozenset({"/health", "/ready"})
_STUDIO_PAGES = frozenset(
    {
        "director",
        "theater",
        "start",
        "chapters",
        "review",
        "world",
        "characters",
        "threads",
        "stats",
        "artifacts",
        "settings",
    }
)


def _format_window_label(window_seconds: int) -> str:
    if window_seconds % 3600 == 0:
        return f"{window_seconds // 3600} 小时"
    if window_seconds % 60 == 0:
        return f"{window_seconds // 60} 分钟"
    return f"{window_seconds} 秒"


def _client_identifier(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "").strip()
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class _ExampleRunRateLimiter:
    def __init__(self, limit: int, window_seconds: int):
        self.limit = max(0, int(limit))
        self.window_seconds = max(1, int(window_seconds))
        self._lock = threading.Lock()
        self._events: dict[str, list[float]] = {}

    def consume(self, client_id: str) -> None:
        if self.limit <= 0:
            return
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            events = [stamp for stamp in self._events.get(client_id, []) if stamp > cutoff]
            if len(events) >= self.limit:
                raise ApiError(
                    (
                        f"内置样例试跑次数已用完，请 {_format_window_label(self.window_seconds)} 后再试；"
                        "或者先把样例文本填入上传区，再使用你自己的 endpoint / Key 运行。"
                    ),
                    429,
                    "Too Many Requests",
                )
            events.append(now)
            self._events[client_id] = events


def _unauthorized_response() -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"title": "Unauthorized", "status": 401, "detail": "需要认证后才能访问。"},
        headers={"WWW-Authenticate": 'Basic realm="TaiJianICU"'},
    )


def _is_authorized(request: Request, settings: AppSettings) -> bool:
    if not settings.web_password:
        return True
    if request.url.path in _AUTH_EXEMPT_PATHS:
        return True
    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Basic "):
        return False
    encoded = auth_header[6:].strip()
    try:
        decoded = base64.b64decode(encoded).decode("utf-8")
    except Exception:
        return False
    username, separator, password = decoded.partition(":")
    if not separator:
        return False
    return secrets.compare_digest(username, settings.web_username) and secrets.compare_digest(
        password,
        settings.web_password,
    )


def _build_runtime_api_override(
    *,
    api_base_url: str,
    api_key: str,
    wire_api: str = "",
) -> WebRuntimeApiOverride | None:
    normalized_base_url = api_base_url.strip()
    normalized_api_key = api_key.strip()
    normalized_wire_api = wire_api.strip()
    if normalized_base_url and not normalized_base_url.startswith(("http://", "https://")):
        raise ApiError("API endpoint 必须以 http:// 或 https:// 开头。", 422, "Invalid Input")
    if normalized_wire_api and normalized_wire_api not in {"chat", "responses"}:
        raise ApiError("Wire API 只支持 chat 或 responses。", 422, "Invalid Input")
    if not normalized_base_url and not normalized_api_key and not normalized_wire_api:
        return None
    return WebRuntimeApiOverride(
        api_base_url=normalized_base_url or None,
        api_key=normalized_api_key or None,
        wire_api=normalized_wire_api or None,
    )


def create_app(
    settings: AppSettings | None = None,
    run_manager: WebRunManager | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    manager = run_manager or WebRunManager(app_settings)
    static_dir = Path(__file__).resolve().parent / "static"

    app = FastAPI(
        title="TaiJianICU Web",
        version="0.4.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = app_settings
    app.state.run_manager = manager
    app.state.honglou_focus_html = None
    app.state.example_rate_limiter = _ExampleRunRateLimiter(
        app_settings.web_example_runs_per_ip,
        app_settings.web_example_window_seconds,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[item.strip() for item in app_settings.web_allowed_origins.split(",") if item.strip()],
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    register_error_handlers(app)

    @app.middleware("http")
    async def basic_auth_guard(request: Request, call_next):
        if not _is_authorized(request, app.state.settings):
            return _unauthorized_response()
        return await call_next(request)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/runs", response_model=list[WebRunSummary])
    async def list_runs() -> list[WebRunSummary]:
        return app.state.run_manager.list_runs()

    @app.get("/api/runs/{run_id}", response_model=WebRunDetail)
    async def get_run(run_id: str) -> WebRunDetail:
        return app.state.run_manager.get_run(run_id)

    @app.get("/api/runs/{run_id}/source-text", response_model=WebRunSourceText)
    async def get_run_source_text(run_id: str) -> WebRunSourceText:
        return app.state.run_manager.get_run_source_text(run_id)

    @app.get("/api/runs/{run_id}/latest-output-text")
    async def get_run_latest_output_text(run_id: str) -> dict[str, str]:
        return {"text_content": app.state.run_manager.get_run_latest_output_text(run_id)}

    @app.get("/api/runs/{run_id}/latest-candidate-text")
    async def get_run_latest_candidate_text(run_id: str) -> dict[str, str]:
        return {"text_content": app.state.run_manager.get_run_latest_candidate_text(run_id)}

    @app.get("/api/runs/{run_id}/director-plan", response_model=WebDirectorPlan)
    async def get_director_plan(run_id: str) -> WebDirectorPlan:
        return app.state.run_manager.get_director_plan(run_id)

    @app.post("/api/runs/{run_id}/director-plan", response_model=WebDirectorPlan)
    async def save_director_plan(
        run_id: str,
        request: WebDirectorPlanUpdate,
    ) -> WebDirectorPlan:
        return app.state.run_manager.save_director_plan(run_id, request)

    @app.get("/api/benchmarks", response_model=list[WebBenchmarkSummary])
    async def list_benchmarks() -> list[WebBenchmarkSummary]:
        return app.state.run_manager.list_benchmarks()

    @app.get("/api/benchmarks/{dataset_name}/{case_name}", response_model=WebBenchmarkDetail)
    async def get_benchmark(dataset_name: str, case_name: str) -> WebBenchmarkDetail:
        return app.state.run_manager.get_benchmark(dataset_name, case_name)

    @app.get("/api/config", response_model=WebRuntimeConfig)
    async def get_runtime_config() -> WebRuntimeConfig:
        return app.state.run_manager.get_runtime_config()

    @app.post("/api/runtime/connection-test", response_model=WebRuntimeConnectionTestResult)
    async def test_runtime_connection(
        request: WebRuntimeConnectionTestRequest,
    ) -> WebRuntimeConnectionTestResult:
        return await app.state.run_manager.test_runtime_connection(request)

    @app.get("/api/examples", response_model=list[WebExampleSummary])
    async def list_examples() -> list[WebExampleSummary]:
        return app.state.run_manager.list_examples()

    @app.get("/api/examples/{example_id}", response_model=WebExampleDetail)
    async def get_example(example_id: str) -> WebExampleDetail:
        return app.state.run_manager.get_example(example_id)

    @app.get("/api/showcase", response_model=WebPublicShowcase | None)
    async def get_public_showcase() -> WebPublicShowcase | None:
        return app.state.run_manager.get_public_showcase()

    @app.post("/api/examples/{example_id}/preview-run", response_model=WebRunSummary, status_code=201)
    async def create_example_preview_run(example_id: str) -> WebRunSummary:
        return app.state.run_manager.load_example_preview_run(example_id=example_id)

    @app.post("/api/runs", response_model=WebRunSummary, status_code=201)
    async def create_run(
        file: UploadFile = File(...),
        chapters: int = Form(1),
        start_chapter: int = Form(1),
        goal_hint: str = Form(""),
        session_name: str = Form(""),
        planning_mode: str = Form("balanced"),
        new_character_budget: int | None = Form(None),
        new_location_budget: int | None = Form(None),
        new_faction_budget: int | None = Form(None),
        skeleton_candidates: int | None = Form(None),
        draft_candidates: int | None = Form(None),
        style_model: str = Form(""),
        plot_model: str = Form(""),
        draft_model: str = Form(""),
        quality_model: str = Form(""),
        lightrag_model_name: str = Form(""),
        api_base_url: str = Form(""),
        api_key: str = Form(""),
        wire_api: str = Form(""),
        use_existing_index: bool = Form(False),
        overwrite: bool = Form(False),
    ) -> WebRunSummary:
        if not file.filename:
            raise ApiError("请上传一个文本文件。", 422, "Invalid Input")
        if not file.filename.lower().endswith(".txt"):
            raise ApiError("当前只支持 .txt 文本文件。", 422, "Invalid Input")
        content = await file.read()
        if not content:
            raise ApiError("上传文件为空。", 422, "Invalid Input")

        input_path, suggested_name = app.state.run_manager.save_uploaded_text(file.filename, content)
        runtime_api_override = _build_runtime_api_override(
            api_base_url=api_base_url,
            api_key=api_key,
            wire_api=wire_api,
        )
        request = WebRunRequest(
            session_name=session_name.strip() or None,
            chapters=chapters,
            start_chapter=start_chapter,
            goal_hint=goal_hint.strip() or None,
            planning_mode=planning_mode,  # pydantic validates enum values
            new_character_budget=new_character_budget,
            new_location_budget=new_location_budget,
            new_faction_budget=new_faction_budget,
            skeleton_candidates=skeleton_candidates,
            draft_candidates=draft_candidates,
            style_model=style_model.strip() or None,
            plot_model=plot_model.strip() or None,
            draft_model=draft_model.strip() or None,
            quality_model=quality_model.strip() or None,
            lightrag_model_name=lightrag_model_name.strip() or None,
            use_existing_index=use_existing_index,
            overwrite=overwrite,
        )
        return app.state.run_manager.start_run(
            input_path=input_path,
            input_filename=file.filename,
            request=request,
            runtime_api_override=runtime_api_override,
        )

    @app.post("/api/revival/runs", response_model=WebRunSummary, status_code=201)
    async def create_revival_run(
        file: UploadFile = File(...),
        start_chapter: int = Form(1),
        goal_hint: str = Form(""),
        session_name: str = Form(""),
        planning_mode: str = Form("balanced"),
        new_character_budget: int | None = Form(None),
        new_location_budget: int | None = Form(None),
        new_faction_budget: int | None = Form(None),
        style_model: str = Form(""),
        plot_model: str = Form(""),
        draft_model: str = Form(""),
        quality_model: str = Form(""),
        lightrag_model_name: str = Form(""),
        api_base_url: str = Form(""),
        api_key: str = Form(""),
        wire_api: str = Form(""),
        use_existing_index: bool = Form(False),
    ) -> WebRunSummary:
        if not file.filename:
            raise ApiError("请上传一个文本文件。", 422, "Invalid Input")
        if not file.filename.lower().endswith(".txt"):
            raise ApiError("当前只支持 .txt 文本文件。", 422, "Invalid Input")
        content = await file.read()
        if not content:
            raise ApiError("上传文件为空。", 422, "Invalid Input")
        input_path, _suggested_name = app.state.run_manager.save_uploaded_text(file.filename, content)
        request = WebRunRequest(
            session_name=session_name.strip() or None,
            chapters=1,
            start_chapter=start_chapter,
            goal_hint=goal_hint.strip() or None,
            planning_mode=planning_mode,  # type: ignore[arg-type]
            new_character_budget=new_character_budget,
            new_location_budget=new_location_budget,
            new_faction_budget=new_faction_budget,
            style_model=style_model.strip() or None,
            plot_model=plot_model.strip() or None,
            draft_model=draft_model.strip() or None,
            quality_model=quality_model.strip() or None,
            lightrag_model_name=lightrag_model_name.strip() or None,
            use_existing_index=use_existing_index,
        )
        runtime_api_override = _build_runtime_api_override(
            api_base_url=api_base_url,
            api_key=api_key,
            wire_api=wire_api,
        )
        return app.state.run_manager.start_revival_analysis_run(
            input_path=input_path,
            input_filename=file.filename,
            request=request,
            runtime_api_override=runtime_api_override,
        )

    @app.post("/api/theater/runs", response_model=WebRunSummary, status_code=201)
    async def create_theater_run(
        file: UploadFile = File(...),
        start_chapter: int = Form(1),
        goal_hint: str = Form(""),
        session_name: str = Form(""),
        planning_mode: str = Form("balanced"),
        new_character_budget: int | None = Form(None),
        new_location_budget: int | None = Form(None),
        new_faction_budget: int | None = Form(None),
        style_model: str = Form(""),
        plot_model: str = Form(""),
        draft_model: str = Form(""),
        quality_model: str = Form(""),
        lightrag_model_name: str = Form(""),
        api_base_url: str = Form(""),
        api_key: str = Form(""),
        wire_api: str = Form(""),
        use_existing_index: bool = Form(False),
    ) -> WebRunSummary:
        if not file.filename:
            raise ApiError("请上传一个文本文件。", 422, "Invalid Input")
        if not file.filename.lower().endswith(".txt"):
            raise ApiError("当前只支持 .txt 文本文件。", 422, "Invalid Input")
        content = await file.read()
        if not content:
            raise ApiError("上传文件为空。", 422, "Invalid Input")
        input_path, _suggested_name = app.state.run_manager.save_uploaded_text(file.filename, content)
        request = WebRunRequest(
            session_name=session_name.strip() or None,
            chapters=1,
            start_chapter=start_chapter,
            goal_hint=goal_hint.strip() or None,
            planning_mode=planning_mode,  # type: ignore[arg-type]
            new_character_budget=new_character_budget,
            new_location_budget=new_location_budget,
            new_faction_budget=new_faction_budget,
            style_model=style_model.strip() or None,
            plot_model=plot_model.strip() or None,
            draft_model=draft_model.strip() or None,
            quality_model=quality_model.strip() or None,
            lightrag_model_name=lightrag_model_name.strip() or None,
            use_existing_index=use_existing_index,
        )
        runtime_api_override = _build_runtime_api_override(
            api_base_url=api_base_url,
            api_key=api_key,
            wire_api=wire_api,
        )
        starter = getattr(app.state.run_manager, "start_theater_run", None)
        if not callable(starter):
            return app.state.run_manager.start_revival_analysis_run(
                input_path=input_path,
                input_filename=file.filename,
                request=request,
                runtime_api_override=runtime_api_override,
            )
        return starter(
            input_path=input_path,
            input_filename=file.filename,
            request=request,
            runtime_api_override=runtime_api_override,
        )

    @app.post("/api/revival/runs/{run_id}/arc-selection", response_model=WebRunSummary)
    async def select_revival_arc(
        run_id: str,
        request: WebArcSelectionRequest,
    ) -> WebRunSummary:
        return app.state.run_manager.select_revival_arc(run_id, request)

    @app.get(
        "/api/revival/runs/{run_id}/director-constraints",
        response_model=DirectorIntentTranslation,
    )
    async def get_revival_director_constraints(run_id: str) -> DirectorIntentTranslation:
        return app.state.run_manager.get_director_constraints(run_id)

    @app.post(
        "/api/revival/runs/{run_id}/director-constraints",
        response_model=DirectorIntentTranslation,
    )
    async def save_revival_director_constraints(
        run_id: str,
        request: DirectorIntentTranslation,
    ) -> DirectorIntentTranslation:
        return app.state.run_manager.save_director_constraints(run_id, request)

    @app.post(
        "/api/revival/runs/{run_id}/trust-report/revision-notes",
        response_model=WebRunDetail,
    )
    async def save_revival_trust_revision_notes(
        run_id: str,
        request: WebTrustRevisionNotesUpdate,
    ) -> WebRunDetail:
        return app.state.run_manager.save_trust_revision_notes(run_id, request)

    @app.post(
        "/api/revival/runs/{run_id}/trust-report/revision-run",
        response_model=WebRunSummary,
    )
    async def restart_revival_from_trust_revision_notes(
        run_id: str,
        request: WebTrustRevisionNotesUpdate,
    ) -> WebRunSummary:
        return app.state.run_manager.restart_revival_generation_from_revision_notes(run_id, request)

    @app.post("/api/revival/runs/{run_id}/blind-challenge", response_model=WebRunDetail)
    async def save_revival_blind_challenge(
        run_id: str,
        request: WebBlindChallengeRatingRequest,
    ) -> WebRunDetail:
        return app.state.run_manager.save_blind_challenge_rating(run_id, request)

    @app.get("/api/theater/bookshelf", response_model=list[WebTheaterBookshelfItem])
    async def list_theater_bookshelf() -> list[WebTheaterBookshelfItem]:
        return app.state.run_manager.list_theater_bookshelf()

    @app.get("/api/runs/{run_id}/story-tree", response_model=StoryTree)
    async def get_story_tree(run_id: str) -> StoryTree:
        return app.state.run_manager.get_story_tree(run_id)

    @app.post("/api/runs/{run_id}/story-tree/activate", response_model=StoryTree)
    async def activate_story_tree_node(
        run_id: str,
        request: WebStoryTreeActivateRequest,
    ) -> StoryTree:
        return app.state.run_manager.activate_story_tree_node(run_id, request)

    @app.post("/api/runs/{run_id}/story-tree/choices", response_model=StoryTree)
    async def generate_story_tree_choices(
        run_id: str,
        request: WebStoryTreeChoicesRequest,
    ) -> StoryTree:
        return await app.state.run_manager.generate_story_tree_choices(run_id, request)

    @app.post("/api/runs/{run_id}/story-tree/branch", response_model=StoryTree)
    async def branch_story_tree(
        run_id: str,
        request: WebStoryTreeBranchRequest,
    ) -> StoryTree:
        return app.state.run_manager.branch_story_tree(run_id, request)

    @app.post("/api/runs/{run_id}/story-tree/free-action", response_model=StoryTree)
    async def branch_story_tree_free_action(
        run_id: str,
        request: WebStoryTreeFreeActionRequest,
    ) -> StoryTree:
        return app.state.run_manager.branch_story_tree_free_action(run_id, request)

    @app.post("/api/runs/{run_id}/story-tree/nodes/{node_id}/edit-text", response_model=StoryTree)
    async def update_story_node_text(
        run_id: str,
        node_id: str,
        request: WebStoryNodeTextUpdateRequest,
    ) -> StoryTree:
        return app.state.run_manager.update_story_node_text(run_id, node_id, request)

    @app.post("/api/runs/{run_id}/story-tree/visual-bible", response_model=StoryTree)
    async def save_story_tree_visual_bible(
        run_id: str,
        request: VisualBible,
    ) -> StoryTree:
        return app.state.run_manager.save_story_tree_visual_bible(run_id, request)

    @app.post("/api/runs/{run_id}/story-tree/nodes/{node_id}/media", response_model=StoryTree)
    async def generate_story_node_media(
        run_id: str,
        node_id: str,
        request: WebStoryNodeMediaRequest,
    ) -> StoryTree:
        return await app.state.run_manager.generate_story_node_media(run_id, node_id, request)

    @app.post("/api/runs/{run_id}/story-tree/nodes/{node_id}/media/upload", response_model=StoryTree)
    async def upload_story_node_media(
        run_id: str,
        node_id: str,
        file: UploadFile = File(...),
        beat_id: str = Form(""),
        edition_flags: str = Form(""),
        choice_id: str = Form(""),
        character_name: str = Form(""),
    ) -> StoryTree:
        content = await file.read()
        return app.state.run_manager.upload_story_node_media(
            run_id=run_id,
            node_id=node_id,
            filename=file.filename or "upload.png",
            content=content,
            beat_id=beat_id.strip() or None,
            edition_flags=edition_flags.split(",") if edition_flags else [],
            choice_id=choice_id.strip() or None,
            character_name=character_name.strip() or None,
        )

    @app.get(
        "/api/runs/{run_id}/story-tree/nodes/{node_id}/storyboard-pack",
        response_model=DirectorStoryboardPack,
    )
    async def get_story_node_storyboard_pack(
        run_id: str,
        node_id: str,
        custom_prompt: str = "",
        flags: str = "",
    ) -> DirectorStoryboardPack:
        return app.state.run_manager.get_story_node_storyboard_pack(
            run_id,
            node_id,
            custom_prompt=custom_prompt,
            flags=set(flags.split(",")) if flags else None,
        )

    @app.post("/api/runs/{run_id}/story-tree/nodes/{node_id}/beats", response_model=StoryTree)
    async def split_story_node_beats(
        run_id: str,
        node_id: str,
        request: WebStoryNodeBeatsRequest,
    ) -> StoryTree:
        return app.state.run_manager.split_story_node_beats(run_id, node_id, request)

    @app.get("/api/runs/{run_id}/story-tree/export", response_model=WebStoryTreeExport)
    async def export_story_tree(
        run_id: str,
        node_id: str | None = None,
        format: str = "txt",
        flags: str = "",
    ) -> WebStoryTreeExport:
        return app.state.run_manager.export_story_tree_text(
            run_id, node_id=node_id, fmt=format, flags=set(flags.split(",")) if flags else None
        )

    @app.get("/api/runs/{run_id}/media/{filename}")
    async def get_run_media(run_id: str, filename: str) -> FileResponse:
        file_path = app.state.run_manager.get_run_media_file(run_id, filename)
        return FileResponse(file_path)

    def _reader_delegate():
        if hasattr(app.state.run_manager, "list_reader_works"):
            return app.state.run_manager
        fallback = getattr(app.state, "_fallback_reader_manager", None)
        if fallback is None:
            fallback = WebRunManager(app.state.settings)
            app.state._fallback_reader_manager = fallback
        return fallback

    @app.get("/api/reader/works", response_model=list[ReaderWorkSummary])
    async def list_reader_works() -> list[ReaderWorkSummary]:
        return _reader_delegate().list_reader_works()

    @app.get("/api/reader/works/{work_id}", response_model=ReaderWorkDetail)
    async def get_reader_work(work_id: str) -> ReaderWorkDetail:
        return _reader_delegate().get_reader_work(work_id)

    @app.get("/api/reader/works/{work_id}/media/{filename}")
    async def get_reader_work_media(work_id: str, filename: str) -> FileResponse:
        file_path = _reader_delegate().resolve_reader_media_file(
            work_id,
            filename,
            static_dir=static_dir,
        )
        return FileResponse(file_path)

    @app.post("/api/reader/works/{work_id}/explore", response_model=ReaderExploreResponse)
    async def explore_reader_work(
        work_id: str,
        request: ReaderExploreRequest,
    ) -> ReaderExploreResponse:
        return await _reader_delegate().explore_reader_work(work_id, request)

    def _render_honglou_focus_html() -> str:
        cached = app.state.honglou_focus_html
        if isinstance(cached, str) and cached:
            return cached
        from pipeline.honglou_focus import build_honglou_focus
        from pipeline.html_exporter import export_playable_theater_html

        book = build_honglou_focus(_reader_delegate().get_reader_work("honglou_dream"), static_dir)
        rendered = export_playable_theater_html(book, static_dir)
        app.state.honglou_focus_html = rendered
        return rendered

    @app.get("/api/reader/works/{work_id}/export-html")
    async def export_reader_work_html(work_id: str, focus: bool = False) -> Response:
        if work_id == "honglou_dream" and focus:
            html_content = _render_honglou_focus_html()
            safe_ascii = "honglou-focus"
            utf8_name = quote("红楼梦·五折连映.html")
            return HTMLResponse(
                content=html_content,
                headers={
                    "Content-Disposition": f"attachment; filename=\"{safe_ascii}.html\"; filename*=UTF-8''{utf8_name}",
                    "Cache-Control": "no-store",
                },
            )
        detail, html_content = _reader_delegate().export_reader_work_html(
            work_id,
            static_dir=static_dir,
        )
        safe_ascii = re.sub(r"[^a-zA-Z0-9_-]+", "-", detail.work_id).strip("-") or "interactive-story"
        utf8_name = quote(f"{detail.title or safe_ascii}.html")
        return HTMLResponse(
            content=html_content,
            headers={
                "Content-Disposition": f"attachment; filename=\"{safe_ascii}.html\"; filename*=UTF-8''{utf8_name}",
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/runs/{run_id}/publish-status", response_model=PublishStatusResponse)
    async def get_run_publish_status(run_id: str) -> PublishStatusResponse:
        method = getattr(app.state.run_manager, "get_publish_status", None)
        if method is None:
            return PublishStatusResponse(published=False, work=None)
        return method(run_id)

    @app.post("/api/runs/{run_id}/publish", response_model=PublishStatusResponse)
    async def publish_run(
        run_id: str,
        request: PublishWorkRequest,
    ) -> PublishStatusResponse:
        method = getattr(app.state.run_manager, "publish_run_to_reader", None)
        if method is None:
            raise ApiError("当前运行管理器不支持发布到阅读者平台。", 501, "Not Implemented")
        try:
            return method(run_id, request)
        except ValueError as exc:
            raise ApiError(str(exc), 400, "Bad Request") from exc

    @app.post("/api/runs/{run_id}/unpublish", response_model=PublishStatusResponse)
    async def unpublish_run(run_id: str) -> PublishStatusResponse:
        method = getattr(app.state.run_manager, "unpublish_run", None)
        if method is None:
            return PublishStatusResponse(published=False, work=None)
        return method(run_id)

    @app.post("/api/examples/{example_id}/runs", response_model=WebRunSummary, status_code=201)
    async def create_example_run(
        http_request: Request,
        example_id: str,
        chapters: int = Form(1),
        start_chapter: int = Form(1),
        goal_hint: str = Form(""),
        session_name: str = Form(""),
        planning_mode: str = Form("balanced"),
        new_character_budget: int | None = Form(None),
        new_location_budget: int | None = Form(None),
        new_faction_budget: int | None = Form(None),
        skeleton_candidates: int | None = Form(None),
        draft_candidates: int | None = Form(None),
        style_model: str = Form(""),
        plot_model: str = Form(""),
        draft_model: str = Form(""),
        quality_model: str = Form(""),
        lightrag_model_name: str = Form(""),
        api_base_url: str = Form(""),
        api_key: str = Form(""),
        wire_api: str = Form(""),
        use_existing_index: bool = Form(False),
        overwrite: bool = Form(False),
    ) -> WebRunSummary:
        runtime_api_override = _build_runtime_api_override(
            api_base_url=api_base_url,
            api_key=api_key,
            wire_api=wire_api,
        )
        run_request = WebRunRequest(
            session_name=session_name.strip() or None,
            chapters=chapters,
            start_chapter=start_chapter,
            goal_hint=goal_hint.strip() or None,
            planning_mode=planning_mode,
            new_character_budget=new_character_budget,
            new_location_budget=new_location_budget,
            new_faction_budget=new_faction_budget,
            skeleton_candidates=skeleton_candidates,
            draft_candidates=draft_candidates,
            style_model=style_model.strip() or None,
            plot_model=plot_model.strip() or None,
            draft_model=draft_model.strip() or None,
            quality_model=quality_model.strip() or None,
            lightrag_model_name=lightrag_model_name.strip() or None,
            use_existing_index=use_existing_index,
            overwrite=overwrite,
        )
        uses_server_budget = runtime_api_override is None or not runtime_api_override.api_key
        if uses_server_budget:
            app.state.example_rate_limiter.consume(_client_identifier(http_request))
        return app.state.run_manager.start_example_run(
            example_id=example_id,
            request=run_request,
            runtime_api_override=runtime_api_override,
        )

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(static_dir / "landing.html")

    @app.get("/studio-worker.js", include_in_schema=False)
    async def studio_worker() -> FileResponse:
        return FileResponse(
            static_dir / "studio-worker.js", media_type="text/javascript",
            headers={"Cache-Control": "no-cache"},
        )

    @app.get("/product", include_in_schema=False)
    async def product() -> FileResponse:
        return FileResponse(static_dir / "product.html")

    @app.get("/showcase", include_in_schema=False)
    async def showcase() -> FileResponse:
        return FileResponse(static_dir / "showcase.html")

    @app.get("/docs", include_in_schema=False)
    async def docs() -> FileResponse:
        return FileResponse(static_dir / "docs.html")

    @app.get("/about", include_in_schema=False)
    async def about() -> FileResponse:
        return FileResponse(static_dir / "about.html")

    @app.get("/play", include_in_schema=False)
    async def play_lobby() -> Response:
        page = static_dir / "reader-lobby.html"
        if page.is_file():
            return FileResponse(page)
        return HTMLResponse(
            "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
            "<title>TaiJianICU 互动影游大厅</title></head>"
            "<body><main id='reader-lobby'><h1>TaiJianICU 互动影游大厅</h1></main></body></html>"
        )

    @app.get("/play/{work_id}", include_in_schema=False)
    async def play_work(work_id: str, focus: bool = False) -> Response:
        if work_id == "honglou_dream" and focus:
            return HTMLResponse(_render_honglou_focus_html())
        page = static_dir / "reader.html"
        if page.is_file():
            return FileResponse(page)
        safe_id = html.escape(work_id)
        return HTMLResponse(
            f"<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
            f"<title>TaiJianICU 互动影游 · {safe_id}</title></head>"
            f"<body><main id='reader-theater' data-work-id='{safe_id}'>"
            f"<h1>TaiJianICU 互动影游放映厅</h1></main></body></html>"
        )

    @app.get("/studio", include_in_schema=False)
    async def studio() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/studio/{studio_page}", include_in_schema=False)
    async def studio_page(studio_page: str) -> FileResponse:
        if studio_page not in _STUDIO_PAGES:
            raise HTTPException(status_code=404)
        return FileResponse(static_dir / "index.html")

    app.mount("/static", StaticFiles(directory=static_dir), name="static")
    return app
