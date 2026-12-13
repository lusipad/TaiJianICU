from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from core.models.story_tree import StoryTree


class PublishedWorkRecord(BaseModel):
    """Internal persistent record stored in `<runs_root>/published_works.json`."""

    model_config = ConfigDict(extra="ignore")

    work_id: str
    run_id: str = ""
    title: str
    subtitle: str = ""
    author_label: str = "匿名创作者"
    genre: str = "互动影游"
    tags: list[str] = Field(default_factory=list)
    synopsis: str = ""
    cover_url: str = "/static/theater/scene-yizhuan.jpg"
    allow_reader_branching: bool = True
    is_builtin: bool = False
    published_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PublishedWorkCatalogFile(BaseModel):
    schema_version: str = "1.0"
    works: list[PublishedWorkRecord] = Field(default_factory=list)


class ReaderWorkSummary(BaseModel):
    """Public reader-facing work summary. Never exposes run_id, disk paths, or keys."""

    work_id: str
    title: str
    subtitle: str = ""
    author_label: str = ""
    genre: str = ""
    tags: list[str] = Field(default_factory=list)
    synopsis: str = ""
    cover_url: str = ""
    allow_reader_branching: bool = True
    is_builtin: bool = False
    published_at: datetime
    updated_at: datetime
    total_nodes: int = 0
    completed_nodes: int = 0
    total_endings: int = 0
    total_clues: int = 0
    estimated_minutes: int = 5
    play_url: str
    export_html_url: str


class ReaderWorkDetail(ReaderWorkSummary):
    """Public reader-facing playable work payload with sanitized StoryTree."""

    tree: StoryTree
    capabilities: dict[str, bool] = Field(
        default_factory=lambda: {
            "allow_reader_branching": True,
            "server_llm_configured": False,
            "accepts_byo_runtime": True,
        }
    )


class PublishWorkRequest(BaseModel):
    work_id: str | None = Field(default=None, max_length=64)
    title: str | None = Field(default=None, max_length=120)
    subtitle: str | None = Field(default=None, max_length=200)
    author_label: str | None = Field(default=None, max_length=80)
    genre: str | None = Field(default=None, max_length=40)
    tags: list[str] | None = Field(default=None, max_length=12)
    synopsis: str | None = Field(default=None, max_length=1000)
    cover_url: str | None = Field(default=None, max_length=300)
    allow_reader_branching: bool = True


class PublishStatusResponse(BaseModel):
    published: bool
    work: ReaderWorkSummary | None = None


ReaderExploreGenerator = Literal["prebuilt", "server_llm", "byo_llm"]
