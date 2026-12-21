from __future__ import annotations

import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Callable
from uuid import uuid4

from config.settings import AppSettings

if TYPE_CHECKING:
    from core.llm.litellm_client import LiteLLMService
from core.models.published_work import (
    PublishedWorkCatalogFile,
    PublishedWorkRecord,
    ReaderWorkDetail,
    ReaderWorkSummary,
)
from core.models.story_tree import (
    StoryBranchNode,
    StoryChoiceOption,
    StoryNodeMedia,
    StoryTree,
)
from pipeline.honglou_theater_script import build_honglou_complete_tree, expand_honglou_tree
from pipeline.sample_theater_script import build_rainy_night_complete_tree
from pipeline.story_tree import StoryTreeService
from webapp.builtin_examples import BUILT_IN_EXAMPLES

BUILTIN_WORK_ID = "sample_novel"
HONGLOU_WORK_ID = "honglou_dream"
BUILTIN_WORK_IDS: tuple[str, ...] = (BUILTIN_WORK_ID, HONGLOU_WORK_ID)
_BUILTIN_REQUIRED_NODES: dict[str, str] = {
    BUILTIN_WORK_ID: "node_ch6_grand_truth",
    HONGLOU_WORK_ID: "node_hl_ch120",
}
_WORK_ID_SAFE_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_BUILTIN_PUBLISHED_AT = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
_BUILTIN_HONGLOU_PUBLISHED_AT = datetime(2025, 12, 31, 0, 0, 0, tzinfo=timezone.utc)
_STATIC_THEATER_PREFIX = "/static/theater/"
_DEFAULT_COVER_URL = "/static/theater/scene-yizhuan.jpg"
_HONGLOU_COVER_URL = "/static/theater/scene-honglou-xiaoxiang.jpg"
_CREATOR_FALLBACK_COVER_URL = "/static/theater/scene-warehouse.jpg"


class ReaderPermissionError(PermissionError):
    """Raised when a reader attempts an action disallowed for a published work."""


class ReaderCredentialsRequiredError(ValueError):
    """Raised when AI branch generation requires LLM credentials that are not configured."""


def is_safe_media_filename(filename: str) -> bool:
    if not filename or len(filename) > 255:
        return False
    if "/" in filename or "\\" in filename or ".." in filename or "\x00" in filename:
        return False
    return Path(filename).name == filename


def slugify_work_id(value: str) -> str:
    cleaned = _WORK_ID_SAFE_RE.sub("-", (value or "").strip()).strip("-").lower()
    return cleaned[:48]


def sanitize_reader_media_url(
    work_id: str,
    raw_url: str | None,
    filename: str | None = None,
) -> str | None:
    """Rewrite any internal run media URL into a reader-safe URL.

    Only permits `/static/theater/<safe_name>` or `/api/reader/works/<work_id>/media/<safe_name>`.
    Never exposes run_id or local disk paths.
    """
    cleaned_url = (raw_url or "").strip()
    if cleaned_url.startswith(_STATIC_THEATER_PREFIX):
        basename = cleaned_url[len(_STATIC_THEATER_PREFIX) :]
        if is_safe_media_filename(basename):
            return f"{_STATIC_THEATER_PREFIX}{basename}"
        return None

    reader_prefix = f"/api/reader/works/{work_id}/media/"
    if cleaned_url.startswith(reader_prefix):
        basename = cleaned_url[len(reader_prefix) :]
        if is_safe_media_filename(basename):
            return f"{reader_prefix}{basename}"
        return None

    if cleaned_url.startswith("/api/runs/") and "/media/" in cleaned_url:
        basename = cleaned_url.rsplit("/media/", 1)[-1]
        if is_safe_media_filename(basename):
            return f"{reader_prefix}{basename}"
        return None

    cleaned_filename = (filename or "").strip()
    if cleaned_filename and is_safe_media_filename(cleaned_filename):
        return f"{reader_prefix}{cleaned_filename}"

    return None


def _sanitize_media_object(work_id: str, media: StoryNodeMedia) -> StoryNodeMedia:
    safe_img_name = (
        Path(media.image_filename).name
        if media.image_filename and is_safe_media_filename(Path(media.image_filename).name)
        else None
    )
    safe_vid_name = (
        Path(media.video_filename).name
        if media.video_filename and is_safe_media_filename(Path(media.video_filename).name)
        else None
    )
    return media.model_copy(
        update={
            "image_filename": safe_img_name,
            "image_url": sanitize_reader_media_url(work_id, media.image_url, safe_img_name),
            "vertical_image_url": sanitize_reader_media_url(work_id, media.vertical_image_url),
            "music_url": sanitize_reader_media_url(work_id, media.music_url),
            "image_error": None,
            "video_filename": safe_vid_name,
            "video_url": sanitize_reader_media_url(work_id, media.video_url, safe_vid_name),
            "video_error": None,
        }
    )


def sanitize_story_tree_for_reader(work_id: str, tree: StoryTree) -> StoryTree:
    """Deep-copy and strip any internal run_ids, paths, or unsafe URLs from StoryTree."""
    sanitized = tree.model_copy(deep=True)
    sanitized.tree_id = work_id
    sanitized.source_filename = ""

    sanitized.visual_bible = sanitized.visual_bible.model_copy(
        update={
            "character_anchors": [
                anchor.model_copy(
                    update={
                        "portrait_filename": (
                            Path(anchor.portrait_filename).name
                            if anchor.portrait_filename
                            and is_safe_media_filename(Path(anchor.portrait_filename).name)
                            else None
                        ),
                        "portrait_url": sanitize_reader_media_url(
                            work_id,
                            anchor.portrait_url,
                            anchor.portrait_filename,
                        ),
                    }
                )
                for anchor in sanitized.visual_bible.character_anchors
            ]
        }
    )

    clean_nodes: dict[str, StoryBranchNode] = {}
    for node_id, node in sanitized.nodes.items():
        for edition in node.editions:
            if edition.ending:
                edition.ending.image_url = sanitize_reader_media_url(work_id, edition.ending.image_url)
            edition.portrait_overrides = {
                name: url
                for name, raw in edition.portrait_overrides.items()
                if (url := sanitize_reader_media_url(work_id, raw))
            }
            for beat in edition.beats:
                beat.media = _sanitize_media_object(work_id, beat.media)
        for ending in [node.ending, *node.ending_variants]:
            if ending:
                ending.image_url = sanitize_reader_media_url(work_id, ending.image_url)
        node.portrait_overrides = {
            name: url
            for name, raw in node.portrait_overrides.items()
            if (url := sanitize_reader_media_url(work_id, raw))
        }
        clean_beats = [
            beat.model_copy(update={"media": _sanitize_media_object(work_id, beat.media)})
            for beat in node.beats
        ]
        clean_choices = [
            choice.model_copy(
                update={
                    "preview_image_filename": (
                        Path(choice.preview_image_filename).name
                        if choice.preview_image_filename
                        and is_safe_media_filename(Path(choice.preview_image_filename).name)
                        else None
                    ),
                    "preview_image_url": sanitize_reader_media_url(
                        work_id,
                        choice.preview_image_url,
                        choice.preview_image_filename,
                    ),
                }
            )
            for choice in node.choices
        ]
        clean_nodes[node_id] = node.model_copy(
            update={
                "source_run_id": "",
                "error_message": None,
                "media": _sanitize_media_object(work_id, node.media),
                "beats": clean_beats,
                "choices": clean_choices,
            }
        )

    sanitized.nodes = clean_nodes
    if sanitized.root_node_id in clean_nodes:
        sanitized.active_node_id = sanitized.root_node_id
    return sanitized


def pick_best_cover_url(work_id: str, tree: StoryTree, preferred_url: str | None = None) -> str:
    candidate = sanitize_reader_media_url(work_id, preferred_url)
    if candidate:
        return candidate
    root = tree.nodes.get(tree.root_node_id)
    if root and root.media.image_url:
        safe = sanitize_reader_media_url(work_id, root.media.image_url, root.media.image_filename)
        if safe:
            return safe
    active = tree.nodes.get(tree.active_node_id)
    if active and active.media.image_url:
        safe = sanitize_reader_media_url(work_id, active.media.image_url, active.media.image_filename)
        if safe:
            return safe
    for node in tree.nodes.values():
        if node.media.image_url:
            safe = sanitize_reader_media_url(work_id, node.media.image_url, node.media.image_filename)
            if safe:
                return safe
    return _DEFAULT_COVER_URL if work_id == BUILTIN_WORK_ID else _CREATOR_FALLBACK_COVER_URL


def estimate_reading_minutes(tree: StoryTree) -> int:
    total_chars = sum(
        len((node.text or "").strip())
        for node in tree.nodes.values()
        if node.status in {"root", "completed", "completed_with_warnings"}
    )
    if total_chars <= 0:
        return 3
    return max(3, min(120, round(total_chars / 420)))


def build_reader_work_summary(record: PublishedWorkRecord, tree: StoryTree) -> ReaderWorkSummary:
    stats = tree.exploration_stats()
    cover_url = pick_best_cover_url(record.work_id, tree, record.cover_url)
    return ReaderWorkSummary(
        work_id=record.work_id,
        title=record.title,
        subtitle=record.subtitle,
        author_label=record.author_label,
        genre=record.genre,
        tags=list(record.tags),
        synopsis=record.synopsis,
        cover_url=cover_url,
        allow_reader_branching=record.allow_reader_branching,
        is_builtin=record.is_builtin,
        published_at=record.published_at,
        updated_at=max(record.updated_at, tree.updated_at) if not record.is_builtin else record.updated_at,
        total_nodes=stats["node_count"],
        completed_nodes=stats["completed_nodes"],
        total_endings=stats["unlocked_endings"],
        total_clues=stats["total_clues"],
        estimated_minutes=estimate_reading_minutes(tree),
        play_url=f"/play/{record.work_id}",
        export_html_url=f"/api/reader/works/{record.work_id}/export-html",
    )


def build_reader_work_detail(
    record: PublishedWorkRecord,
    tree: StoryTree,
    *,
    server_llm_configured: bool,
    active_node_id: str | None = None,
) -> ReaderWorkDetail:
    sanitized_tree = sanitize_story_tree_for_reader(record.work_id, tree)
    if active_node_id and active_node_id in sanitized_tree.nodes:
        sanitized_tree.active_node_id = active_node_id
    summary = build_reader_work_summary(record, sanitized_tree)
    return ReaderWorkDetail(
        **summary.model_dump(),
        tree=sanitized_tree,
        capabilities={
            "allow_reader_branching": bool(record.allow_reader_branching),
            "server_llm_configured": bool(server_llm_configured),
            "accepts_byo_runtime": True,
        },
    )


def build_builtin_sample_record() -> PublishedWorkRecord:
    return PublishedWorkRecord(
        work_id=BUILTIN_WORK_ID,
        run_id="",
        title="雨夜追魂",
        subtitle="青石城雨夜悬疑 · 16 幕 6 章长篇分支 · 6 重结局 · 免 Key 畅玩",
        author_label="TaiJianICU 官方示范剧场",
        genre="东方悬疑武侠",
        tags=["雨夜悬疑", "多结局", "线索解谜", "官方精选"],
        synopsis=(
            "青石城骤雨夜，沈家半块黑玉离奇失窃。你在城南义庄发现刻着「顾」字的暗纹铜扣，"
            "旧友顾行舟与神秘客卿苏晚相继现身，刀鞘缠黑线的捕头踹开铺门——"
            "每一次抉择都将改写人物羁绊，集齐关键铁证更可解锁隐藏真结局。"
        ),
        cover_url=_DEFAULT_COVER_URL,
        allow_reader_branching=True,
        is_builtin=True,
        published_at=_BUILTIN_PUBLISHED_AT,
        updated_at=_BUILTIN_PUBLISHED_AT,
    )


def build_builtin_honglou_record() -> PublishedWorkRecord:
    return PublishedWorkRecord(
        work_id=HONGLOU_WORK_ID,
        run_id="",
        title="红楼梦·后四十回全本",
        subtitle="第 81–120 回独立续写 · 互动电影与全本阅读 · 39 条外篇 · 239 幕 141 种结局 · 免 Key 畅玩",
        author_label="TaiJianICU 长篇续写全本示范",
        genre="古典文学",
        tags=["互动电影", "红楼全本", "后四十回", "多结局", "官方精选"],
        synopsis=(
            "芙蓉花下，宝玉改了一篇诔文。怡红院里，麝月却找出晴雯补雀金裘剩的半截线。"
            "从第八十一回起，每回都可转入园中人的外篇。带着旧事回到全本，或随她们走到各自的结局。"
            "迎春归来、潇湘立誓、连夜请医、寒夜留灯，四次选择改变后文。第一百二十回共有二十四种收场。"
        ),
        cover_url=_HONGLOU_COVER_URL,
        allow_reader_branching=True,
        is_builtin=True,
        published_at=_BUILTIN_HONGLOU_PUBLISHED_AT,
        updated_at=_BUILTIN_HONGLOU_PUBLISHED_AT,
    )


def build_builtin_record(work_id: str) -> PublishedWorkRecord:
    if work_id == HONGLOU_WORK_ID:
        return build_builtin_honglou_record()
    return build_builtin_sample_record()


def build_fresh_builtin_sample_tree() -> StoryTree:
    example = BUILT_IN_EXAMPLES["sample_novel"]
    showcase = example.showcase
    tree = build_rainy_night_complete_tree(
        tree_id=BUILTIN_WORK_ID,
        source_filename="",
        source_text=example.text_content,
        showcase_excerpt=showcase.output_excerpt if showcase else "",
        evaluation_summary=showcase.evaluation_summary if showcase else "原创示范章节，节奏克制。",
        source_run_id="",
    )
    tree.active_node_id = tree.root_node_id
    return tree


def build_fresh_builtin_honglou_tree() -> StoryTree:
    example = BUILT_IN_EXAMPLES["honglou_dream"]
    tree = build_honglou_complete_tree(
        tree_id=HONGLOU_WORK_ID,
        source_filename="",
        source_text=example.text_content,
        source_run_id="",
    )
    tree.active_node_id = tree.root_node_id
    return tree


def build_fresh_builtin_tree(work_id: str = BUILTIN_WORK_ID) -> StoryTree:
    if work_id == HONGLOU_WORK_ID:
        return build_fresh_builtin_honglou_tree()
    return build_fresh_builtin_sample_tree()


class PublishedWorkStore:
    """Persists creator-published work records to `<runs_root>/published_works.json`."""

    FILENAME = "published_works.json"

    def __init__(self, runs_root: Path):
        self.runs_root = runs_root
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self.runs_root / self.FILENAME

    def load_all(self) -> list[PublishedWorkRecord]:
        with self._lock:
            return self._load_unlocked()

    def _load_unlocked(self) -> list[PublishedWorkRecord]:
        if not self.path.is_file():
            return []
        try:
            catalog = PublishedWorkCatalogFile.model_validate_json(self.path.read_text(encoding="utf-8"))
            return list(catalog.works)
        except Exception:
            return []

    def _save_unlocked(self, records: list[PublishedWorkRecord]) -> None:
        self.runs_root.mkdir(parents=True, exist_ok=True)
        payload = PublishedWorkCatalogFile(works=records)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def get_by_work_id(self, work_id: str) -> PublishedWorkRecord | None:
        with self._lock:
            for item in self._load_unlocked():
                if item.work_id == work_id:
                    return item
            return None

    def get_by_run_id(self, run_id: str) -> PublishedWorkRecord | None:
        with self._lock:
            for item in self._load_unlocked():
                if item.run_id == run_id:
                    return item
            return None

    def upsert(self, record: PublishedWorkRecord) -> PublishedWorkRecord:
        with self._lock:
            records = self._load_unlocked()
            updated: list[PublishedWorkRecord] = []
            replaced = False
            for item in records:
                if item.work_id == record.work_id or (record.run_id and item.run_id == record.run_id):
                    if not replaced:
                        updated.append(record)
                        replaced = True
                else:
                    updated.append(item)
            if not replaced:
                updated.append(record)
            self._save_unlocked(updated)
            return record

    def remove_by_run_id(self, run_id: str) -> bool:
        with self._lock:
            records = self._load_unlocked()
            remaining = [item for item in records if item.run_id != run_id]
            if len(remaining) == len(records):
                return False
            self._save_unlocked(remaining)
            return True


class ReaderCatalogService:
    """Handles built-in + creator-published works, media security, and reader exploration."""

    def __init__(
        self,
        settings: AppSettings,
        story_tree_service: StoryTreeService | None = None,
    ):
        self.settings = settings
        self.store = PublishedWorkStore(settings.web_runs_dir)
        self.story_tree_service = story_tree_service or StoryTreeService()
        self._builtin_tree_lock = threading.Lock()

    @property
    def builtin_session_tree_path(self) -> Path:
        return self.builtin_session_tree_path_for(BUILTIN_WORK_ID)

    def builtin_session_tree_path_for(self, work_id: str = BUILTIN_WORK_ID) -> Path:
        safe_id = work_id if work_id in BUILTIN_WORK_IDS else BUILTIN_WORK_ID
        return self.settings.web_dir / "reader_sessions" / f"{safe_id}_tree.json"

    def is_server_llm_configured(self, settings: AppSettings | None = None) -> bool:
        target = settings or self.settings
        return bool(
            (target.runtime_api_key or "").strip()
            or (target.runtime_api_base_url or "").strip()
            or (target.deepseek_api_key or "").strip()
            or (target.openai_api_key or "").strip()
            or (target.gemini_api_key or "").strip()
        )

    def load_builtin_tree(self, work_id: str = BUILTIN_WORK_ID) -> StoryTree:
        safe_id = work_id if work_id in BUILTIN_WORK_IDS else BUILTIN_WORK_ID
        required_node = _BUILTIN_REQUIRED_NODES.get(safe_id, "root")
        with self._builtin_tree_lock:
            path = self.builtin_session_tree_path_for(safe_id)
            if path.is_file():
                try:
                    loaded = StoryTree.model_validate_json(path.read_text(encoding="utf-8"))
                    has_expected_anchors = (
                        (len(loaded.visual_bible.character_anchors) >= 6 and len(loaded.fate_flags) >= 4)
                        if safe_id == HONGLOU_WORK_ID
                        else True
                    )
                    if loaded.root_node_id in loaded.nodes and required_node in loaded.nodes and has_expected_anchors:
                        if safe_id == HONGLOU_WORK_ID:
                            expand_honglou_tree(loaded)
                        return loaded
                except Exception:
                    pass
            return build_fresh_builtin_tree(safe_id)

    def save_builtin_tree(self, tree: StoryTree, work_id: str | None = None) -> Path:
        target_id = work_id or (tree.tree_id if tree.tree_id in BUILTIN_WORK_IDS else BUILTIN_WORK_ID)
        safe_id = target_id if target_id in BUILTIN_WORK_IDS else BUILTIN_WORK_ID
        with self._builtin_tree_lock:
            path = self.builtin_session_tree_path_for(safe_id)
            path.parent.mkdir(parents=True, exist_ok=True)
            sanitized = sanitize_story_tree_for_reader(safe_id, tree)
            sanitized.updated_at = datetime.now(timezone.utc)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(sanitized.model_dump_json(indent=2), encoding="utf-8")
            tmp.replace(path)
            return path

    def resolve_record(self, work_id: str) -> PublishedWorkRecord | None:
        if work_id in BUILTIN_WORK_IDS:
            return build_builtin_record(work_id)
        return self.store.get_by_work_id(work_id)

    def allocate_work_id(self, requested_id: str | None, fallback_title: str, run_id: str) -> str:
        existing_records = self.store.load_all()
        taken = {item.work_id for item in existing_records if item.run_id != run_id}
        taken.update(BUILTIN_WORK_IDS)

        if requested_id and requested_id.strip():
            candidate = slugify_work_id(requested_id)
            if not candidate:
                raise ValueError("自定义作品 ID 仅支持字母、数字、连字符或下划线。")
            if candidate in taken:
                raise ValueError(f"作品 ID「{candidate}」已被占用，请更换一个标识。")
            return candidate

        base = slugify_work_id(fallback_title) or "story"
        suffix = (slugify_work_id(run_id) or uuid4().hex)[:8]
        candidate = f"{base}-{suffix}"
        while candidate in taken:
            candidate = f"{base}-{uuid4().hex[:8]}"
        return candidate

    def list_reader_works(
        self,
        tree_loader: Callable[[PublishedWorkRecord], StoryTree | None],
    ) -> list[ReaderWorkSummary]:
        summaries: list[ReaderWorkSummary] = []

        for builtin_id in BUILTIN_WORK_IDS:
            builtin_record = build_builtin_record(builtin_id)
            builtin_tree = self.load_builtin_tree(builtin_id)
            summaries.append(build_reader_work_summary(builtin_record, builtin_tree))

        for record in self.store.load_all():
            if record.work_id in BUILTIN_WORK_IDS:
                continue
            tree = tree_loader(record)
            if tree is None:
                continue
            summaries.append(build_reader_work_summary(record, tree))

        summaries.sort(key=lambda item: (item.is_builtin, item.updated_at), reverse=True)
        return summaries

    def resolve_media_file(
        self,
        *,
        work_id: str,
        filename: str,
        static_dir: Path,
        session_dir_for_record: Callable[[PublishedWorkRecord], Path | None],
    ) -> Path:
        if not is_safe_media_filename(filename):
            raise ValueError("非法的媒体文件名。")

        record = self.resolve_record(work_id)
        if record is None:
            raise FileNotFoundError(f"找不到已发布的互动作品：{work_id}")

        allowed_dirs: list[Path] = []
        if not record.is_builtin:
            session_dir = session_dir_for_record(record)
            if session_dir is not None:
                allowed_dirs.append((session_dir / "story_media").resolve())
                allowed_dirs.append((session_dir / "media").resolve())
        allowed_dirs.append((static_dir / "theater").resolve())

        for base_dir in allowed_dirs:
            if not base_dir.is_dir():
                continue
            candidate = (base_dir / filename).resolve()
            if base_dir in candidate.parents and candidate.is_file():
                return candidate

        raise FileNotFoundError("找不到对应的视觉媒体文件。")

    @staticmethod
    def find_prebuilt_target_node(
        tree: StoryTree,
        parent_node_id: str,
        choice_id: str | None,
    ) -> str | None:
        if not choice_id:
            return None
        parent = tree.nodes.get(parent_node_id)
        if parent is None:
            return None
        choice = next((item for item in parent.choices if item.id == choice_id), None)
        if choice is None:
            return None

        candidates: list[str] = []
        direct_target = getattr(choice, "target_node_id", None)
        if isinstance(direct_target, str) and direct_target:
            candidates.append(direct_target)
        candidates.extend(choice.child_node_ids)

        for target_id in candidates:
            target = tree.nodes.get(target_id)
            if target is not None and target.status in {"root", "completed", "completed_with_warnings"}:
                return target_id

        for node in tree.nodes.values():
            if (
                node.parent_id == parent_node_id
                and node.choice_id == choice_id
                and node.status in {"completed", "completed_with_warnings"}
            ):
                return node.node_id
        return None

    async def generate_reader_branch_node(
        self,
        *,
        tree: StoryTree,
        parent_node_id: str,
        choice: StoryChoiceOption,
        action_text: str | None,
        tone: str | None,
        run_settings: AppSettings,
        source_run_id: str = "",
        flags: set[str] | None = None,
    ) -> StoryBranchNode:
        """Generate and attach a new interactive chapter node using LiteLLMService + StoryTreeService."""
        parent = tree.nodes.get(parent_node_id)
        if parent is None:
            raise KeyError(f"找不到剧情节点：{parent_node_id}")

        pending = self.story_tree_service.create_pending_branch_node(
            tree=tree,
            parent_node_id=parent_node_id,
            choice=choice,
            source_run_id=source_run_id,
        )

        from core.llm.litellm_client import LiteLLMService

        llm_service = LiteLLMService(run_settings)
        draft_model = run_settings.models.draft_model
        plot_model = run_settings.models.plot_model

        parent = parent.for_flags(flags or set())
        recent_story = tree.export_path_text(parent_node_id, flags=flags)[-3200:]
        next_chapter = parent.chapter_number + 1
        characters = [
            f"{anchor.name}（{anchor.appearance or anchor.costume}）"
            for anchor in tree.visual_bible.character_anchors[:6]
        ]
        clues_summary = [f"{c.name}：{c.summary}" for c in parent.clues[:6]]
        relationships_summary = [
            f"{rel.character_name}（信任{rel.trust}/紧张{rel.tension}，{rel.mood}）"
            for rel in parent.relationships[:5]
        ]

        directive = (action_text or "").strip() or choice.hook_excerpt or choice.title
        tone_hint = (tone or choice.tone_tag or "悬疑沉浸").strip()

        system_prompt = (
            "你是一位顶级中文互动影游与悬疑小说编剧。"
            "请严格延续原作的人称、语言质感、节奏和人物声口，直接写出下一幕完整正文（约 600–1100 字），"
            "不要写任何元解释、提纲或系统说明，用自然分段和精准对白推进剧情并留出下一次抉择的悬念。"
        )
        user_prompt = (
            f"【作品名称】《{tree.work_title}》\n"
            f"【当前目标】第 {next_chapter} 章：{choice.title}\n"
            f"【基调与张力】{tone_hint}\n"
            f"【读者抉择/行动】{directive}\n"
            f"【登场人物】{'；'.join(characters) or '延续上文核心人物'}\n"
            f"【当前羁绊】{'；'.join(relationships_summary) or '延续上文关系'}\n"
            f"【已知线索】{'；'.join(clues_summary) or '无新增物证'}\n\n"
            f"【前情正文末尾】\n{recent_story}\n\n"
            f"请直接输出第 {next_chapter} 章正文（第一行可写「第{next_chapter}章 {choice.title}」）。"
        )

        try:
            response = await llm_service.complete_text(
                model=draft_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.72,
                max_tokens=min(2400, run_settings.models.chapter_max_tokens),
                operation="reader_branch_explore",
            )
            generated_text = (response.text or "").strip()
            if not generated_text:
                raise RuntimeError("模型未返回有效剧情正文。")
        except Exception as exc:
            self.story_tree_service.fail_branch_node(
                tree=tree,
                node_id=pending.node_id,
                error_message=str(exc),
            )
            raise

        # Update pending text first so next-choice generation sees the new scene
        pending.text = generated_text
        try:
            next_choices = await self.story_tree_service.generate_next_choices(
                tree=tree,
                parent_node_id=pending.node_id,
                goal_hint=directive,
                flags=flags,
                llm_service=llm_service,
                model_name=plot_model,
            )
        except Exception:
            next_choices = await self.story_tree_service.generate_next_choices(
                tree=tree,
                parent_node_id=pending.node_id,
                goal_hint=directive,
            )

        completed = self.story_tree_service.complete_branch_node(
            tree=tree,
            node_id=pending.node_id,
            text=generated_text,
            title=choice.title,
            status="completed",
            quality_summary="阅读者实时探索分支",
            next_choices=next_choices,
            activate=True,
        )
        # Carry forward parent's visual media as gentle fallback if no new image is generated
        if not completed.media.image_url and parent.media.image_url:
            completed.media = parent.media.model_copy(deep=True)
        self.story_tree_service.auto_split_beats(tree=tree, node_id=completed.node_id, beat_count=2)
        return completed
