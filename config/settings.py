from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _resource_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return Path(__file__).resolve().parent.parent


def _runtime_paths() -> tuple[Path, Path]:
    if not getattr(sys, "frozen", False):
        root = _resource_dir()
        return root, root / ".env"
    binary_dir = Path(sys.executable).resolve().parent
    bundle = binary_dir.parent.parent
    if sys.platform != "darwin" or bundle.suffix != ".app" or binary_dir.name != "MacOS":
        return binary_dir, binary_dir / ".env"

    portable_dir = bundle.parent
    app_dir = portable_dir
    if portable_dir.name == "Applications" or not os.access(portable_dir, os.W_OK):
        app_dir = Path.home() / "Library" / "Application Support" / "TaiJianICU"
    # Existing bundles may already contain manuscripts and settings.
    legacy_data = binary_dir / "data"
    if not (app_dir / "data").exists() and legacy_data.is_dir() and os.access(legacy_data, os.W_OK):
        app_dir = binary_dir
    for location in (app_dir, portable_dir, binary_dir):
        if (location / ".env").is_file():
            return app_dir, location / ".env"
    return app_dir, app_dir / ".env"


RESOURCE_DIR = _resource_dir()
APP_DIR, DOTENV_PATH = _runtime_paths()
ROOT_DIR = RESOURCE_DIR


class ModelRoutes(BaseModel):
    plot_model: str = "deepseek/deepseek-v4-flash"
    draft_model: str = "deepseek/deepseek-v4-flash"
    style_model: str = "deepseek/deepseek-v4-flash"
    quality_model: str = "deepseek/deepseek-v4-flash"
    lightrag_model_name: str = "deepseek-v4-flash"
    deepseek_model_name: str = "deepseek-v4-flash"
    deepseek_base_url: str = "https://api.deepseek.com"
    max_tokens: int = 4096
    chapter_max_tokens: int = 6144


class MediaRoutes(BaseModel):
    image_provider: Literal["auto", "openai", "gemini", "libtv", "comfyui", "storyboard_svg", "disabled"] = "auto"
    image_model: str = "gpt-image-1"
    image_api_base_url: str | None = None
    image_api_key: str | None = None
    image_size: str = "1536x1024"
    video_provider: Literal["auto", "libtv", "metaso", "gemini_flow", "openai_compat", "comfyui", "disabled"] = "auto"
    video_model: str = "sora-2"
    video_api_base_url: str | None = None
    video_api_key: str | None = None
    video_duration_seconds: int = 5
    libtv_access_key: str | None = None
    libtv_base_url: str = "https://im.liblib.tv"
    libtv_model: str = "kling-v2"
    metaso_api_key: str | None = None
    metaso_base_url: str = "https://api.metaso.cn/v1"
    metaso_model: str = "minimax-h3"
    gemini_video_model: str = "veo-3.1-generate-preview"
    gemini_video_with_audio: bool = True
    comfyui_base_url: str = "http://127.0.0.1:8188"
    timeout_seconds: float = 120.0


class RuntimeTuning(BaseModel):
    rag_query_mode: Literal["local", "global", "hybrid", "naive", "mix", "bypass"] = (
        "mix"
    )
    chunk_size: int = 1800
    chunk_overlap: int = 200
    style_excerpt_chars: int = 12000
    recent_story_excerpt_chars: int = 20000
    consistency_retry_limit: int = 2
    default_scene_count: int = 4
    embedding_backend: Literal["local-hash", "openai"] = "local-hash"
    embedding_dim: int = 384
    embedding_model: str = "text-embedding-3-small"
    top_k: int = 10
    chunk_top_k: int = 5
    quality_threshold: float = 0.65
    quality_retry_limit: int = 1
    blind_judge_retry_limit: int = 1
    blind_judge_confidence_threshold: float = 0.6
    skeleton_candidate_count: int = 1
    draft_candidate_count: int = 1
    llm_request_timeout_seconds: float = 180.0
    llm_retry_attempts: int = 4
    llm_retry_backoff_seconds: float = 2.0


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=DOTENV_PATH,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    deepseek_api_key: str | None = Field(default=None, alias="DEEPSEEK_API_KEY")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    runtime_api_base_url: str | None = None
    runtime_api_key: str | None = None
    runtime_wire_api: Literal["chat", "responses"] = "chat"
    runtime_reasoning_effort: (
        Literal["none", "minimal", "low", "medium", "high", "xhigh"] | None
    ) = Field(default=None, alias="TAIJIAN_REASONING_EFFORT")

    work_dir: Path = APP_DIR / "data"
    input_dir: Path = APP_DIR / "data" / "input"
    output_dir: Path = APP_DIR / "data" / "output"
    sessions_dir: Path = APP_DIR / "data" / "sessions"
    lightrag_dir: Path = APP_DIR / "data" / "lightrag"
    benchmarks_dir: Path = APP_DIR / "data" / "benchmarks"
    web_dir: Path = APP_DIR / "data" / "web"
    web_uploads_dir: Path = APP_DIR / "data" / "web" / "uploads"
    web_runs_dir: Path = APP_DIR / "data" / "web" / "runs"
    prompts_dir: Path = RESOURCE_DIR / "config" / "prompts"
    references_dir: Path = RESOURCE_DIR / "config" / "references"
    web_host: str = "127.0.0.1"
    web_port: int = 8000
    web_username: str = Field(default="admin", alias="TAIJIAN_WEB_USERNAME")
    web_password: str | None = Field(default=None, alias="TAIJIAN_WEB_PASSWORD")
    web_model_options: str = Field(default="", alias="TAIJIAN_WEB_MODEL_OPTIONS")
    web_example_runs_per_ip: int = Field(default=3, alias="TAIJIAN_WEB_EXAMPLE_RUNS_PER_IP")
    web_example_window_seconds: int = Field(default=3600, alias="TAIJIAN_WEB_EXAMPLE_WINDOW_SECONDS")
    web_allowed_origins: str = (
        "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:3000,"
        "http://localhost:3000,http://127.0.0.1:5173,http://localhost:5173"
    )

    models: ModelRoutes = Field(default_factory=ModelRoutes)
    media: MediaRoutes = Field(default_factory=MediaRoutes)
    tuning: RuntimeTuning = Field(default_factory=RuntimeTuning)

    @property
    def deepseek_ready(self) -> bool:
        return bool(self.deepseek_api_key)

    def ensure_directories(self) -> None:
        for path in (
            self.work_dir,
            self.input_dir,
            self.output_dir,
            self.sessions_dir,
            self.lightrag_dir,
            self.benchmarks_dir,
            self.web_dir,
            self.web_uploads_dir,
            self.web_runs_dir,
            self.references_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def prompt_path(self, relative_path: str) -> Path:
        return self.prompts_dir / relative_path


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    settings = AppSettings(_env_file=DOTENV_PATH)
    getenv = {**dotenv_values(DOTENV_PATH), **os.environ}.get
    settings.models.plot_model = getenv("TAIJIAN_PLOT_MODEL", settings.models.plot_model)
    settings.models.draft_model = getenv("TAIJIAN_DRAFT_MODEL", settings.models.draft_model)
    settings.models.style_model = getenv("TAIJIAN_STYLE_MODEL", settings.models.style_model)
    settings.models.quality_model = getenv("TAIJIAN_QUALITY_MODEL", settings.models.quality_model)
    settings.models.lightrag_model_name = getenv(
        "TAIJIAN_LIGHTRAG_MODEL",
        settings.models.lightrag_model_name,
    )
    settings.models.deepseek_base_url = getenv(
        "DEEPSEEK_BASE_URL",
        settings.models.deepseek_base_url,
    )
    settings.runtime_wire_api = getenv(
        "TAIJIAN_WIRE_API",
        settings.runtime_wire_api,
    )
    settings.web_host = getenv("TAIJIAN_WEB_HOST", settings.web_host)
    settings.web_port = int(getenv("TAIJIAN_WEB_PORT", str(settings.web_port)))
    settings.web_username = getenv("TAIJIAN_WEB_USERNAME", settings.web_username)
    settings.web_model_options = getenv(
        "TAIJIAN_WEB_MODEL_OPTIONS",
        settings.web_model_options,
    )
    settings.web_allowed_origins = getenv(
        "TAIJIAN_WEB_ALLOWED_ORIGINS",
        settings.web_allowed_origins,
    )
    settings.tuning.embedding_backend = getenv(
        "TAIJIAN_EMBEDDING_BACKEND",
        settings.tuning.embedding_backend,
    )
    settings.tuning.embedding_model = getenv(
        "TAIJIAN_EMBEDDING_MODEL",
        settings.tuning.embedding_model,
    )
    settings.tuning.recent_story_excerpt_chars = int(
        getenv(
            "TAIJIAN_RECENT_STORY_EXCERPT_CHARS",
            str(settings.tuning.recent_story_excerpt_chars),
        )
    )
    settings.tuning.rag_query_mode = getenv(
        "TAIJIAN_RAG_QUERY_MODE",
        settings.tuning.rag_query_mode,
    )
    settings.tuning.llm_request_timeout_seconds = float(
        getenv(
            "TAIJIAN_LLM_TIMEOUT_SECONDS",
            str(settings.tuning.llm_request_timeout_seconds),
        )
    )
    settings.tuning.llm_retry_attempts = int(
        getenv(
            "TAIJIAN_LLM_RETRY_ATTEMPTS",
            str(settings.tuning.llm_retry_attempts),
        )
    )
    settings.tuning.llm_retry_backoff_seconds = float(
        getenv(
            "TAIJIAN_LLM_RETRY_BACKOFF_SECONDS",
            str(settings.tuning.llm_retry_backoff_seconds),
        )
    )
    settings.tuning.embedding_dim = int(
        getenv("TAIJIAN_EMBEDDING_DIM", str(settings.tuning.embedding_dim))
    )
    settings.tuning.skeleton_candidate_count = int(
        getenv(
            "TAIJIAN_SKELETON_CANDIDATES",
            str(settings.tuning.skeleton_candidate_count),
        )
    )
    settings.tuning.draft_candidate_count = int(
        getenv(
            "TAIJIAN_DRAFT_CANDIDATES",
            str(settings.tuning.draft_candidate_count),
        )
    )
    settings.tuning.blind_judge_retry_limit = int(
        getenv(
            "TAIJIAN_BLIND_JUDGE_RETRIES",
            str(settings.tuning.blind_judge_retry_limit),
        )
    )
    settings.tuning.blind_judge_confidence_threshold = float(
        getenv(
            "TAIJIAN_BLIND_JUDGE_CONFIDENCE_THRESHOLD",
            str(settings.tuning.blind_judge_confidence_threshold),
        )
    )
    settings.media.image_provider = getenv("TAIJIAN_IMAGE_PROVIDER", settings.media.image_provider)
    settings.media.image_model = getenv("TAIJIAN_IMAGE_MODEL", settings.media.image_model)
    settings.media.image_api_base_url = getenv("TAIJIAN_IMAGE_API_BASE_URL") or settings.media.image_api_base_url
    settings.media.image_api_key = getenv("TAIJIAN_IMAGE_API_KEY") or settings.media.image_api_key
    settings.media.image_size = getenv("TAIJIAN_IMAGE_SIZE", settings.media.image_size)
    settings.media.video_provider = getenv("TAIJIAN_VIDEO_PROVIDER", settings.media.video_provider)
    settings.media.video_model = getenv("TAIJIAN_VIDEO_MODEL", settings.media.video_model)
    settings.media.video_api_base_url = getenv("TAIJIAN_VIDEO_API_BASE_URL") or settings.media.video_api_base_url
    settings.media.video_api_key = getenv("TAIJIAN_VIDEO_API_KEY") or settings.media.video_api_key
    settings.media.video_duration_seconds = int(
        getenv("TAIJIAN_VIDEO_DURATION_SECONDS", str(settings.media.video_duration_seconds))
    )
    settings.media.libtv_access_key = getenv("LIBTV_ACCESS_KEY") or settings.media.libtv_access_key
    settings.media.libtv_base_url = getenv("TAIJIAN_LIBTV_BASE_URL", settings.media.libtv_base_url)
    settings.media.libtv_model = getenv("TAIJIAN_LIBTV_MODEL", settings.media.libtv_model)
    settings.media.metaso_api_key = getenv("METASO_API_KEY") or settings.media.metaso_api_key
    settings.media.metaso_base_url = getenv("TAIJIAN_METASO_BASE_URL", settings.media.metaso_base_url)
    settings.media.metaso_model = getenv("TAIJIAN_METASO_MODEL", settings.media.metaso_model)
    settings.media.gemini_video_model = getenv("TAIJIAN_GEMINI_VIDEO_MODEL", settings.media.gemini_video_model)
    raw_audio = getenv("TAIJIAN_GEMINI_VIDEO_AUDIO")
    if raw_audio is not None:
        settings.media.gemini_video_with_audio = str(raw_audio).strip().lower() not in {"0", "false", "no", "off"}
    settings.media.comfyui_base_url = getenv("TAIJIAN_COMFYUI_BASE_URL", settings.media.comfyui_base_url)
    settings.ensure_directories()
    return settings


@lru_cache(maxsize=32)
def load_prompt(relative_path: str) -> str:
    settings = get_settings()
    return settings.prompt_path(relative_path).read_text(encoding="utf-8")


def render_prompt(relative_path: str, **values: Any) -> str:
    normalized = {
        key: value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, indent=2)
        for key, value in values.items()
    }
    return load_prompt(relative_path).format(**normalized)
