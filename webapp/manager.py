from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import threading
from concurrent.futures import Future as ConcurrentFuture
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit
from uuid import uuid4

from pydantic import BaseModel, Field

from config.settings import AppSettings
from core.media.visual_engine import (
    DirectorStoryboardPack,
    DirectorStoryboardPackBuilder,
    MediaGenerationEngine,
    MediaRuntimeOverride,
    VisualPromptComposer,
)
from core.models.arc_outline import ArcOutline
from core.models.chapter_brief import ChapterBrief
from core.models.evaluation import ChapterEvaluation
from core.models.lorebook import LorebookBundle
from core.models.reference_profile import ReferenceProfile
from core.models.revival import (
    BlindChallenge,
    BlindChallengeRating,
    BlindJudgeReport,
    DirectorArcOption,
    DirectorArcOptions,
    DirectorIntentTranslation,
    RevivalDiagnosis,
    RevivalTrustCheck,
    RevivalTrustReport,
    SelectedArc,
    WorkSkill,
)
from core.models.story_state import StoryThread
from core.models.story_tree import StoryBranchNode, StoryChoiceOption, StoryNodeMedia, StoryTree, VisualBible
from core.models.style_profile import ExtractionSnapshot
from core.models.world_model import WorldModel
from pipeline.html_exporter import export_playable_theater_html

if TYPE_CHECKING:
    from core.benchmarking.multi_chapter import MultiChapterBenchmarkReport
    from core.benchmarking.runner import BenchmarkReport
    from core.llm.litellm_client import LiteLLMService
    from orchestrator import PipelineRunResult, RevivalAnalysisResult, TaiJianOrchestrator


def __getattr__(name: str) -> Any:
    if name == "LiteLLMService":
        from core.llm.litellm_client import LiteLLMService

        globals()["LiteLLMService"] = LiteLLMService
        return LiteLLMService
    if name in {"TaiJianOrchestrator", "PipelineRunResult", "RevivalAnalysisResult"}:
        import orchestrator as _orchestrator

        value = getattr(_orchestrator, name)
        globals()[name] = value
        return value
    if name == "BenchmarkReport":
        from core.benchmarking.runner import BenchmarkReport

        globals()["BenchmarkReport"] = BenchmarkReport
        return BenchmarkReport
    if name == "MultiChapterBenchmarkReport":
        from core.benchmarking.multi_chapter import MultiChapterBenchmarkReport

        globals()["MultiChapterBenchmarkReport"] = MultiChapterBenchmarkReport
        return MultiChapterBenchmarkReport
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _lazy(name: str) -> Any:
    cached = globals().get(name)
    if cached is not None:
        return cached
    return __getattr__(name)
from pipeline.honglou_theater_script import build_honglou_complete_tree, expand_honglou_tree
from pipeline.reader_catalog import (
    BUILTIN_WORK_ID,
    BUILTIN_WORK_IDS,
    HONGLOU_WORK_ID,
    ReaderCatalogService,
    build_reader_work_detail,
    build_reader_work_summary,
    pick_best_cover_url,
    sanitize_story_tree_for_reader,
)
from pipeline.revival import DirectorIntentInternalizer, TrustReportBuilder, digest_payload
from pipeline.story_tree import StoryTreeService, StoryTreeStore
from webapp.builtin_examples import BUILT_IN_EXAMPLES, BuiltInExample
from webapp.errors import ApiError
from webapp.models import (
    PublishedWorkRecord,
    PublishStatusResponse,
    PublishWorkRequest,
    ReaderExploreRequest,
    ReaderExploreResponse,
    ReaderWorkDetail,
    ReaderWorkSummary,
    WebDirectorPlan,
    WebDirectorPlanChapterItem,
    WebDirectorPlanUpdate,
    WebExampleDetail,
    WebExampleSummary,
    WebBenchmarkDetail,
    WebBenchmarkSummary,
    WebBlindChallenge,
    WebChapterSummary,
    WebPublicShowcase,
    WebArcSelectionRequest,
    WebBlindChallengeRatingRequest,
    WebRunArtifactPaths,
    WebRuntimeApiOverride,
    WebRuntimeConnectionTestRequest,
    WebRuntimeConnectionTestResult,
    WebRunDetail,
    WebRunMetrics,
    WebRunProgress,
    WebRunRequest,
    WebRunSourceText,
    WebRunSummary,
    WebRuntimeConfig,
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


_SESSION_SAFE = re.compile(r"[^a-zA-Z0-9_-]+")


def _process_exited(pid: int) -> bool:
    try:
        if os.name == "nt":
            import _winapi

            handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
            try:
                return _winapi.WaitForSingleObject(handle, 0) != _winapi.WAIT_TIMEOUT
            finally:
                _winapi.CloseHandle(handle)
        os.kill(pid, 0)
    except OSError as error:
        return isinstance(error, ProcessLookupError) or getattr(error, "winerror", None) == 87
    return False


class WebRunManager:
    def __init__(self, settings: AppSettings):
        self.settings = settings
        self._lock = threading.Lock()
        self._runtime_lock = threading.Lock()
        self._story_tree_lock = threading.Lock()
        self._runs: dict[str, WebRunDetail] = {}
        self._async_loop: asyncio.AbstractEventLoop | None = None
        self._async_thread: threading.Thread | None = None
        self._async_futures: dict[str, ConcurrentFuture[None]] = {}
        self._trust_report_builder = TrustReportBuilder()
        self._story_tree_store = StoryTreeStore()
        self._story_tree_service = StoryTreeService(self._story_tree_store)
        self._reader_catalog = ReaderCatalogService(settings, self._story_tree_service)
        self._static_dir = Path(__file__).resolve().parent / "static"
        self._load_existing_runs()

    def _run_file(self, run_id: str) -> Path:
        return self.settings.web_runs_dir / f"{run_id}.json"

    def _session_dir(self, session_name: str) -> Path:
        return self.settings.sessions_dir / session_name

    def _director_plan_path(self, session_name: str) -> Path:
        return self._session_dir(session_name) / "director_plan.json"

    def _director_constraints_path(self, session_name: str) -> Path:
        return self._session_dir(session_name) / "director_constraints.json"

    def _trust_report_path(self, session_name: str) -> Path:
        return self._session_dir(session_name) / "trust_report.json"

    def _previous_trust_report_path(self, session_name: str) -> Path:
        return self._session_dir(session_name) / "previous_trust_report.json"

    def _benchmark_report_files(self) -> list[Path]:
        return sorted(
            self.settings.benchmarks_dir.glob("*/cases/*/report/benchmark_report.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )

    def _multi_benchmark_report_files(self) -> list[Path]:
        return sorted(
            self.settings.benchmarks_dir.glob("*/cases/*/multi_report/multi_chapter_report.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )

    def _load_existing_runs(self) -> None:
        for path in sorted(self.settings.web_runs_dir.glob("*.json")):
            try:
                run = WebRunDetail.model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if (
                run.status in {"queued", "running", "analyzing", "generating"}
                and run.owner_pid and _process_exited(run.owner_pid)
            ):
                run.status = "failed"
                run.error_message = "工作台在任务完成前已退出。已有走向可在导演计划中重新选择，否则请重新分析原稿。"
                run.progress.message = "运行已中断"
                run.updated_at = datetime.now(timezone.utc)
                self._persist(run)
            run = self._ensure_story_previews(run)
            run = self._ensure_arc_options_digest(run)
            self._runs[run.id] = run

    def _persist(self, run: WebRunDetail) -> None:
        record = run.model_dump(mode="json", exclude={"requires_runtime_connection"})
        if run.temporary_connection_digest is not None:
            record["temporary_connection_digest"] = run.temporary_connection_digest
        self._run_file(run.id).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    def _ensure_story_previews(self, run: WebRunDetail) -> WebRunDetail:
        if run.latest_source_preview and run.latest_source_preview_label:
            return run

        source_label = None
        source_preview = None
        previous_output_path = None
        if len(run.output_paths) >= 2:
            previous_output_path = Path(run.output_paths[-2])
        if previous_output_path is not None and previous_output_path.exists():
            source_label = "上文衔接"
            source_preview = self._excerpt_text(
                previous_output_path.read_text(encoding="utf-8"),
                take="tail",
                max_blocks=5,
                max_chars=1600,
            )
        elif run.input_path:
            input_path = Path(run.input_path)
            if input_path.exists():
                source_label = "原文断点"
                source_preview = self._excerpt_text(
                    input_path.read_text(encoding="utf-8"),
                    take="tail",
                    max_blocks=5,
                    max_chars=1600,
                )

        if source_label is None or source_preview is None:
            return run
        hydrated = run.model_copy(
            update={
                "latest_source_preview_label": source_label,
                "latest_source_preview": source_preview,
            }
        )
        self._persist(hydrated)
        return hydrated

    def _ensure_arc_options_digest(self, run: WebRunDetail) -> WebRunDetail:
        if run.arc_options_digest or run.arc_options is None:
            return run
        hydrated = run.model_copy(
            update={"arc_options_digest": self._arc_options_digest(run.arc_options)}
        )
        self._persist(hydrated)
        return hydrated

    def _ensure_director_plan_artifact(self, run: WebRunDetail) -> WebRunDetail:
        plan_path = self._director_plan_path(run.session_name)
        plan_path_str = str(plan_path)
        if run.artifact_paths.director_plan == plan_path_str:
            return run
        if not plan_path.exists():
            return run
        hydrated = run.model_copy(
            update={
                "artifact_paths": run.artifact_paths.model_copy(update={"director_plan": plan_path_str})
            }
        )
        self._persist(hydrated)
        return hydrated

    def _ensure_revival_review_artifacts(self, run: WebRunDetail) -> WebRunDetail:
        session_dir = self._session_dir(run.session_name)
        updates: dict[str, object] = {}
        artifact_updates: dict[str, str] = {}
        constraints_path = session_dir / "director_constraints.json"
        if run.director_constraints is None and constraints_path.exists():
            constraints = self._load_json_model(constraints_path, DirectorIntentTranslation)
            if isinstance(constraints, DirectorIntentTranslation):
                updates["director_constraints"] = constraints
                artifact_updates["director_constraints"] = str(constraints_path)
        trust_path = session_dir / "trust_report.json"
        if run.trust_report is None and trust_path.exists():
            report = self._load_json_model(trust_path, RevivalTrustReport)
            if isinstance(report, RevivalTrustReport):
                updates["trust_report"] = report
                artifact_updates["trust_report"] = str(trust_path)
        previous_trust_path = session_dir / "previous_trust_report.json"
        if previous_trust_path.exists():
            if run.previous_trust_report is None:
                previous_report = self._load_json_model(previous_trust_path, RevivalTrustReport)
                if isinstance(previous_report, RevivalTrustReport):
                    updates["previous_trust_report"] = previous_report
            if run.artifact_paths.previous_trust_report is None:
                artifact_updates["previous_trust_report"] = str(previous_trust_path)
        if not updates and not artifact_updates:
            return run
        if artifact_updates:
            updates["artifact_paths"] = run.artifact_paths.model_copy(update=artifact_updates)
        hydrated = run.model_copy(update=updates)
        self._persist(hydrated)
        return hydrated

    @staticmethod
    def _arc_options_digest(arc_options: DirectorArcOptions) -> str:
        return digest_payload(arc_options.model_dump(mode="json"))

    def _ensure_async_runtime(self) -> asyncio.AbstractEventLoop:
        with self._runtime_lock:
            if self._async_loop is not None and self._async_loop.is_running():
                return self._async_loop

            loop = asyncio.new_event_loop()
            ready = threading.Event()

            def _runner() -> None:
                asyncio.set_event_loop(loop)
                ready.set()
                loop.run_forever()

            thread = threading.Thread(target=_runner, name="web-run-loop", daemon=True)
            thread.start()
            if not ready.wait(timeout=5):
                raise RuntimeError("Web 异步运行时启动超时。")

            self._async_loop = loop
            self._async_thread = thread
            return loop

    def _schedule_run(self, run_id: str, run_settings: AppSettings | None = None) -> None:
        loop = self._ensure_async_runtime()
        future = asyncio.run_coroutine_threadsafe(self._run_pipeline_async(run_id, run_settings), loop)
        with self._runtime_lock:
            self._async_futures[run_id] = future

        def _cleanup(completed: ConcurrentFuture[None]) -> None:
            with self._runtime_lock:
                self._async_futures.pop(run_id, None)
            try:
                completed.result()
            except Exception as exc:
                current = self._runs.get(run_id)
                if current and current.status in {"queued", "running"}:
                    self._update_run(
                        run_id,
                        status="failed",
                        error_message=str(exc),
                        progress=current.progress.model_copy(update={"message": "运行失败"}),
                    )

        future.add_done_callback(_cleanup)

    def _slugify_session(self, value: str) -> str:
        cleaned = _SESSION_SAFE.sub("-", value.strip()).strip("-").lower()
        return cleaned or "novel"

    def _read_text_file(self, content: bytes) -> str:
        for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise ApiError("上传的文本文件无法识别编码，请转为 UTF-8 或 GB18030。", 422, "Invalid Encoding")

    def save_uploaded_text(self, filename: str, content: bytes) -> tuple[Path, str]:
        normalized_text = self._read_text_file(content)
        safe_name = self._slugify_session(Path(filename).stem)
        upload_id = uuid4().hex[:8]
        path = self.settings.web_uploads_dir / f"{safe_name}-{upload_id}.txt"
        path.write_text(normalized_text, encoding="utf-8", newline="")
        return path, safe_name

    def list_runs(self) -> list[WebRunSummary]:
        with self._lock:
            runs = sorted(
                self._runs.values(),
                key=lambda item: item.updated_at,
                reverse=True,
            )
            return [WebRunSummary.model_validate(item.model_dump(mode="json")) for item in runs]

    def get_run(self, run_id: str) -> WebRunDetail:
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                raise ApiError("找不到对应的运行任务。", 404, "Not Found")
            run = self._ensure_story_previews(run)
            run = self._ensure_arc_options_digest(run)
            run = self._ensure_director_plan_artifact(run)
            run = self._ensure_revival_review_artifacts(run)
            self._runs[run.id] = run
            return run.model_copy(deep=True)

    @staticmethod
    def _chapter_plan_status(status: str) -> str:
        normalized = status.strip().lower()
        if normalized.startswith("completed") or normalized == "skipped_existing_output":
            return "done"
        if normalized in {"running", "generating"}:
            return "writing"
        if normalized in {"awaiting_arc_selection", "analyzing"}:
            return "reviewing"
        return "planned"

    def _build_default_director_plan(self, run: WebRunDetail) -> WebDirectorPlan:
        start_chapter = run.request.start_chapter or 1
        requested_chapters = max(1, run.request.chapters or 1)
        chapter_total = max(requested_chapters, len(run.chapter_summaries))
        summary_by_chapter = {item.chapter_number: item for item in run.chapter_summaries}
        queue: list[WebDirectorPlanChapterItem] = []
        for offset in range(chapter_total):
            chapter_number = start_chapter + offset
            summary = summary_by_chapter.get(chapter_number)
            queue.append(
                WebDirectorPlanChapterItem(
                    chapter_number=chapter_number,
                    title=f"第 {chapter_number} 章" if summary else "",
                    goal=(summary.chapter_goal if summary and summary.chapter_goal else run.latest_chapter_goal or ""),
                    status=self._chapter_plan_status(summary.status) if summary else "planned",
                    notes=(
                        f"质检：{summary.quality_verdict}"
                        if summary and summary.quality_verdict
                        else ""
                    ),
                )
            )
        return WebDirectorPlan(
            session_name=run.session_name,
            updated_at=run.updated_at,
            summary=run.latest_chapter_goal or run.request.goal_hint or "",
            chapter_window_start=start_chapter,
            chapter_window_end=start_chapter + chapter_total - 1,
            notes="",
            chapter_queue=queue,
        )

    def get_director_plan(self, run_id: str) -> WebDirectorPlan:
        run = self.get_run(run_id)
        plan = self._load_json_model(self._director_plan_path(run.session_name), WebDirectorPlan)
        if isinstance(plan, WebDirectorPlan):
            return plan
        return self._build_default_director_plan(run)

    def save_director_plan(self, run_id: str, request: WebDirectorPlanUpdate) -> WebDirectorPlan:
        run = self.get_run(run_id)
        path = self._director_plan_path(run.session_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        plan = WebDirectorPlan(
            session_name=run.session_name,
            updated_at=datetime.now(timezone.utc),
            summary=request.summary.strip(),
            chapter_window_start=request.chapter_window_start,
            chapter_window_end=request.chapter_window_end,
            notes=request.notes.strip(),
            chapter_queue=request.chapter_queue,
        )
        path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        self._update_run(
            run_id,
            artifact_paths=run.artifact_paths.model_copy(update={"director_plan": str(path)}),
        )
        return plan

    def get_director_constraints(self, run_id: str) -> DirectorIntentTranslation:
        run = self.get_run(run_id)
        path = self._director_constraints_path(run.session_name)
        constraints = self._load_json_model(path, DirectorIntentTranslation)
        if isinstance(constraints, DirectorIntentTranslation):
            return constraints
        selected_option = None
        if run.arc_options and run.selected_arc:
            selected_option = next(
                (
                    option
                    for option in run.arc_options.options
                    if option.id == run.selected_arc.selected_option_id
                ),
                None,
            )
        return DirectorIntentInternalizer.fallback(
            raw_intent=run.request.goal_hint or "",
            work_skill=run.work_skill,
            selected_option=selected_option,
            warning="未找到导演约束产物，已基于当前任务生成兜底草案。",
        )

    def save_director_constraints(
        self,
        run_id: str,
        request: DirectorIntentTranslation,
    ) -> DirectorIntentTranslation:
        run = self.get_run(run_id)
        if run.status == "generating":
            raise ApiError("章节已开始生成，不能再改导演约束。", 409, "Conflict")
        path = self._director_constraints_path(run.session_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        constraints = DirectorIntentInternalizer.mark_user_edited(request)
        path.write_text(constraints.model_dump_json(indent=2), encoding="utf-8")
        self._update_run(
            run_id,
            director_constraints=constraints,
            artifact_paths=run.artifact_paths.model_copy(update={"director_constraints": str(path)}),
        )
        return constraints

    async def test_runtime_connection(
        self,
        request: WebRuntimeConnectionTestRequest,
    ) -> WebRuntimeConnectionTestResult:
        run_settings = self._settings_for_request(
            WebRunRequest(), WebRuntimeApiOverride.model_validate(request.model_dump())
        )

        model = (request.model or self.get_runtime_config().quality_model).strip() or self.get_runtime_config().quality_model
        llm_service = _lazy("LiteLLMService")(run_settings)
        try:
            response = await llm_service.complete_text(
                model=model,
                messages=[
                    {"role": "system", "content": "你只需回复四个字：连接成功。"},
                    {"role": "user", "content": "请回复连接成功。"},
                ],
                temperature=0.0,
                max_tokens=16,
                operation="runtime_connection_test",
            )
        except Exception as exc:
            raise ApiError(f"连接测试失败：{exc}", 502, "Connection Test Failed") from exc

        preview = response.text.strip() or "连接成功"
        return WebRuntimeConnectionTestResult(
            ok=True,
            model=model,
            wire_api=run_settings.runtime_wire_api,
            response_preview=preview[:200],
        )

    def get_run_source_text(self, run_id: str) -> WebRunSourceText:
        run = self.get_run(run_id)
        if not run.input_path:
            raise ApiError("当前任务没有可读取的原文文件。", 404, "Not Found")
        input_path = Path(run.input_path)
        if not input_path.exists():
            raise ApiError("找不到当前任务对应的原文文件。", 404, "Not Found")
        text_content = input_path.read_text(encoding="utf-8")
        return WebRunSourceText(
            input_filename=run.input_filename,
            text_content=text_content,
            character_count=len(text_content),
        )

    def get_run_latest_output_text(self, run_id: str) -> str:
        run = self.get_run(run_id)
        output = run.artifact_paths.latest_output or next(reversed(run.output_paths), None)
        if output:
            path = Path(output).resolve()
            if path.is_relative_to(self.settings.output_dir.resolve()) and path.is_file():
                return path.read_text(encoding="utf-8")
        elif run.id.startswith("example-preview-"):
            example = BUILT_IN_EXAMPLES.get(run.id.removeprefix("example-preview-"))
            if example and example.showcase:
                return example.showcase.output_excerpt
        raise ApiError("找不到当前任务的章节文件。", 404, "Not Found")

    def _read_candidate(self, session_name: str, chapter_number: int) -> str | None:
        path = (self._session_dir(session_name) / f"chapter_{chapter_number}_revival_candidate.md").resolve()
        if path.is_relative_to(self.settings.sessions_dir.resolve()) and path.is_file():
            return path.read_text(encoding="utf-8")
        return None

    def get_run_latest_candidate_text(self, run_id: str) -> str:
        run = self.get_run(run_id)
        if run.status == "failed" and run.latest_candidate_preview and run.metrics.latest_chapter_number:
            text = self._read_candidate(run.session_name, run.metrics.latest_chapter_number)
            if text:
                return text
        raise ApiError("当前任务没有可供修订的候选稿。", 404, "Not Found")

    def list_benchmarks(self) -> list[WebBenchmarkSummary]:
        items: list[WebBenchmarkSummary] = []
        for path in self._benchmark_report_files():
            try:
                report = _lazy("BenchmarkReport").model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            items.append(
                WebBenchmarkSummary(
                    dataset_name=report.dataset_name,
                    case_name=report.case_name,
                    target_chapter_number=report.target_chapter_number,
                    prefix_chapter_count=report.prefix_chapter_count,
                    winner=report.pairwise.winner,
                    confidence=report.pairwise.confidence,
                    report_json_path=report.report_json_path,
                    report_markdown_path=report.report_markdown_path,
                )
            )
        for path in self._multi_benchmark_report_files():
            try:
                report = _lazy("MultiChapterBenchmarkReport").model_validate_json(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            items.append(
                WebBenchmarkSummary(
                    dataset_name=report.dataset_name,
                    case_name=report.case_name,
                    target_chapter_number=report.target_start_chapter,
                    prefix_chapter_count=report.target_start_chapter - 1,
                    winner=getattr(report, "revival_status", "warning"),
                    confidence=max(0.0, min(1.0, float(report.overall))),
                    report_json_path=report.report_json_path,
                    report_markdown_path=report.report_markdown_path,
                )
            )
        return items

    def get_benchmark(self, dataset_name: str, case_name: str) -> WebBenchmarkDetail:
        path = (
            self.settings.benchmarks_dir
            / dataset_name
            / "cases"
            / case_name
            / "report"
            / "benchmark_report.json"
        )
        if not path.exists():
            multi_path = (
                self.settings.benchmarks_dir
                / dataset_name
                / "cases"
                / case_name
                / "multi_report"
                / "multi_chapter_report.json"
            )
            if not multi_path.exists():
                raise ApiError("找不到对应的 benchmark 报告。", 404, "Not Found")
            report = _lazy("MultiChapterBenchmarkReport").model_validate_json(
                multi_path.read_text(encoding="utf-8")
            )
            issues = [
                f"第{score.chapter_number}章：{issue}"
                for score in report.chapter_scores
                for issue in score.issues
            ]
            return WebBenchmarkDetail(
                dataset_name=report.dataset_name,
                case_name=report.case_name,
                target_chapter_number=report.target_start_chapter,
                prefix_chapter_count=report.target_start_chapter - 1,
                winner=getattr(report, "revival_status", "warning"),
                confidence=max(0.0, min(1.0, float(report.overall))),
                report_json_path=report.report_json_path,
                report_markdown_path=report.report_markdown_path,
                reference_path=report.source_path,
                pairwise_reasoning=[
                    f"连续章节 overall={report.overall:.4f}",
                    f"drift={report.drift:.4f}",
                ],
                system_score=report.overall,
                system_summary=f"{report.chapter_count} 章连续可信回归，状态 {getattr(report, 'revival_status', 'warning')}",
                system_weaknesses=issues[:12],
                revival_status=getattr(report, "revival_status", None),
                revival_issues=issues,
                multi_chapter_scores=[
                    score.model_dump(mode="json") for score in report.chapter_scores
                ],
            )
        report = _lazy("BenchmarkReport").model_validate_json(path.read_text(encoding="utf-8"))
        return WebBenchmarkDetail(
            dataset_name=report.dataset_name,
            case_name=report.case_name,
            target_chapter_number=report.target_chapter_number,
            prefix_chapter_count=report.prefix_chapter_count,
            winner=report.pairwise.winner,
            confidence=report.pairwise.confidence,
            report_json_path=report.report_json_path,
            report_markdown_path=report.report_markdown_path,
            system_output_path=report.system_output_path,
            baseline_output_path=report.baseline_output_path,
            reference_path=report.reference_path,
            pairwise_reasoning=report.pairwise.reasoning,
            system_score=report.system_report.score.overall,
            baseline_score=report.baseline_report.score.overall,
            system_summary=report.system_report.score.summary,
            baseline_summary=report.baseline_report.score.summary,
            system_strengths=report.system_report.score.strengths,
            baseline_strengths=report.baseline_report.score.strengths,
            system_weaknesses=report.system_report.score.weaknesses,
            baseline_weaknesses=report.baseline_report.score.weaknesses,
            system_elapsed_seconds=report.system_report.elapsed_seconds,
            baseline_elapsed_seconds=report.baseline_report.elapsed_seconds,
            total_cost_usd=report.total_usage.total_cost_usd,
            total_tokens=report.total_usage.total_tokens,
        )

    def get_runtime_config(self) -> WebRuntimeConfig:
        endpoint = self.settings.runtime_api_base_url or self.settings.models.deepseek_base_url
        # Only advertise public connection details. A deployment URL may carry
        # credentials in its userinfo, query, or provider-specific path.
        parts = urlsplit(endpoint) if endpoint else None
        public_endpoint = None
        if parts and parts.hostname:
            origin = parts.netloc.rsplit("@", 1)[-1]
            public_path = parts.path if parts.path.rstrip("/") in {"", "/v1", "/api/v1"} else ""
            public_endpoint = f"{parts.scheme}://{origin}{public_path}"
        options = list(
            dict.fromkeys(
                [
                    self.settings.models.style_model,
                    self.settings.models.plot_model,
                    self.settings.models.draft_model,
                    self.settings.models.quality_model,
                    self.settings.models.lightrag_model_name,
                    *[
                        item.strip()
                        for item in getattr(self.settings, "web_model_options", "").split(",")
                        if item.strip()
                    ],
                ]
            )
        )
        return WebRuntimeConfig(
            style_model=self.settings.models.style_model,
            plot_model=self.settings.models.plot_model,
            draft_model=self.settings.models.draft_model,
            quality_model=self.settings.models.quality_model,
            lightrag_model_name=self.settings.models.lightrag_model_name,
            api_base_url=public_endpoint,
            wire_api=self.settings.runtime_wire_api,
            model_options=options,
            image_provider=self.settings.media.image_provider,
            image_model=self.settings.media.image_model,
            video_provider=self.settings.media.video_provider,
            video_model=self.settings.media.video_model,
            libtv_model=self.settings.media.libtv_model,
            metaso_model=self.settings.media.metaso_model,
            gemini_video_model=self.settings.media.gemini_video_model,
        )

    @staticmethod
    def _get_builtin_example(example_id: str) -> BuiltInExample:
        example = BUILT_IN_EXAMPLES.get(example_id)
        if example is None:
            raise ApiError("找不到对应的示例样本。", 404, "Not Found")
        return example

    def _example_trial_limit_note(self) -> str | None:
        limit = max(0, self.settings.web_example_runs_per_ip)
        if limit <= 0:
            return None
        window_seconds = max(1, self.settings.web_example_window_seconds)
        if window_seconds % 3600 == 0:
            window_label = f"{window_seconds // 3600} 小时"
        elif window_seconds % 60 == 0:
            window_label = f"{window_seconds // 60} 分钟"
        else:
            window_label = f"{window_seconds} 秒"
        return (
            f"使用部署默认 Key 的“按当前配置重跑”默认按单 IP 限流：{window_label} 内最多 {limit} 次。"
            "快速试看不消耗额度；如果你填写了自己的 endpoint / Key，重跑也不受这个试用额度限制。"
        )

    def _example_text(self, example_id: str) -> str:
        example = self._get_builtin_example(example_id)
        source_path = self.settings.input_dir / example.input_filename
        if source_path.exists():
            return source_path.read_text(encoding="utf-8")
        return example.text_content

    def _example_input_path_for_preview(self, example: BuiltInExample, manifest_input_path: str | None) -> Path:
        if manifest_input_path:
            candidate = Path(manifest_input_path)
            if candidate.exists():
                return candidate
        source_path = self.settings.input_dir / example.input_filename
        if source_path.exists():
            return source_path
        preview_path = self.settings.web_uploads_dir / f"{Path(example.input_filename).stem}-preview.txt"
        if not preview_path.exists():
            preview_path.write_text(example.text_content, encoding="utf-8")
        return preview_path

    def _build_example_summary(self, example: BuiltInExample) -> WebExampleSummary:
        return WebExampleSummary(
            id=example.id,
            title=example.title,
            description=example.description,
            input_filename=example.input_filename,
            recommended_goal_hint=example.recommended_goal_hint,
            source_excerpt=self._excerpt_text(
                self._example_text(example.id),
                take="head",
                max_blocks=3,
                max_chars=220,
            ),
            usage_hint=example.usage_hint,
            trial_limit_note=self._example_trial_limit_note(),
        )

    def list_examples(self) -> list[WebExampleSummary]:
        return [self._build_example_summary(example) for example in BUILT_IN_EXAMPLES.values()]

    def get_example(self, example_id: str) -> WebExampleDetail:
        example = self._get_builtin_example(example_id)
        summary = self._build_example_summary(example)
        return WebExampleDetail(
            **summary.model_dump(),
            text_content=self._example_text(example_id),
        )

    @staticmethod
    def _excerpt_text(
        text: str,
        *,
        take: str = "head",
        max_blocks: int = 4,
        max_chars: int = 680,
    ) -> str:
        normalized = re.sub(r"(?m)^#{1,6}\s*", "", text)
        normalized = re.sub(r"(?m)^\s*---\s*$", "", normalized)
        blocks = [
            re.sub(r"\s+", " ", block).strip()
            for block in re.split(r"\n\s*\n", normalized)
            if block.strip()
        ]
        if not blocks:
            return "-"
        selected = blocks[:max_blocks] if take == "head" else blocks[-max_blocks:]
        excerpt = "\n\n".join(selected)
        if len(excerpt) <= max_chars:
            return excerpt
        trimmed = excerpt[: max_chars - 1].rstrip()
        if " " in trimmed:
            trimmed = trimmed.rsplit(" ", 1)[0]
        return f"{trimmed}…"

    def get_public_showcase(self) -> WebPublicShowcase | None:
        example = self._get_builtin_example("hongloumeng_120")
        sample_path = self.settings.input_dir / example.input_filename
        showcase = example.showcase
        if showcase is None:
            return None
        showcase_session_name = showcase.artifact_session_name or example.preview_session_name or ""
        chapter_number = showcase.chapter_number
        output_path = self.settings.output_dir / showcase_session_name / f"chapter_{chapter_number}.md"
        evaluation_path = (
            self.settings.sessions_dir
            / showcase_session_name
            / f"chapter_{chapter_number}_evaluation.json"
        )
        brief_path = (
            self.settings.sessions_dir
            / showcase_session_name
            / f"chapter_{chapter_number}_brief.json"
        )

        source_text = self._example_text(example.id)
        if output_path.exists():
            output_text = output_path.read_text(encoding="utf-8")
        else:
            output_text = showcase.output_excerpt
        evaluation = self._load_json_model(evaluation_path, ChapterEvaluation)
        brief = self._load_json_model(brief_path, ChapterBrief)
        score = evaluation.score if evaluation else showcase.scores
        source_stem = sample_path.stem if sample_path.exists() else Path(example.input_filename).stem

        return WebPublicShowcase(
            title=showcase.title,
            source_label=showcase.source_label or f"{source_stem} · 原著断点",
            source_excerpt=self._excerpt_text(source_text, take="tail", max_blocks=4, max_chars=620),
            output_label=showcase.output_label,
            output_excerpt=self._excerpt_text(output_text, take="head", max_blocks=6, max_chars=920),
            chapter_goal=brief.chapter_goal if brief else showcase.chapter_goal,
            evaluation_summary=evaluation.summary if evaluation else showcase.evaluation_summary,
            continuity_score=score.continuity_score if score else None,
            character_score=score.character_score if score else None,
            world_consistency_score=score.world_consistency_score if score else None,
            novelty_score=score.novelty_score if score else None,
            arc_progress_score=score.arc_progress_score if score else None,
        )

    def load_example_preview_run(self, *, example_id: str) -> WebRunSummary:
        example = self._get_builtin_example(example_id)
        if not example.preview_session_name:
            raise ApiError("当前示例没有可复用的预计算结果。", 404, "Not Found")

        manifest_path = self.settings.sessions_dir / example.preview_session_name / "run_manifest.json"
        pipeline_result_cls = _lazy("PipelineRunResult")
        manifest = self._load_json_model(manifest_path, pipeline_result_cls)
        run_id = f"example-preview-{example_id}"
        if not isinstance(manifest, pipeline_result_cls):
            showcase = example.showcase
            if not showcase:
                raise ApiError("当前示例没有随附的续写节选。", 404, "Not Found")
            message = "已打开内置续写节选"
            now = datetime.now(timezone.utc)
            with self._lock:
                existing = self._runs.get(run_id)
                run = WebRunDetail(
                    id=run_id,
                    status="completed",
                    created_at=existing.created_at if existing else now,
                    updated_at=now,
                    session_name=example.preview_session_name,
                    input_filename=example.input_filename,
                    input_path=str(self._example_input_path_for_preview(example, None)),
                    request=WebRunRequest(
                        session_name=example.preview_session_name,
                        goal_hint=showcase.chapter_goal,
                    ),
                    progress=WebRunProgress(total_steps=1, completed_steps=1, message=message),
                    latest_output_preview=showcase.output_excerpt,
                    latest_chapter_goal=showcase.chapter_goal,
                    latest_chapter_evaluation={"summary": showcase.evaluation_summary},
                    log_messages=[message + "。本次预览未调用模型。"],
                )
                self._runs[run_id] = run
                self._persist(run)
            return WebRunSummary.model_validate(run.model_dump())

        preview_input_path = self._example_input_path_for_preview(example, manifest.input_path)
        existing = self._runs.get(run_id)
        chapter_count = max(1, len(manifest.chapters) or 1)
        created_at = existing.created_at if existing else (manifest.started_at or datetime.now(timezone.utc))
        preview_request = WebRunRequest(
            session_name=manifest.session_name,
            chapters=chapter_count,
            start_chapter=manifest.chapters[0].chapter_number if manifest.chapters else 1,
            goal_hint=example.recommended_goal_hint,
            use_existing_index=True,
        )
        run = WebRunDetail(
            id=run_id,
            status="completed",
            created_at=created_at,
            updated_at=datetime.now(timezone.utc),
            session_name=manifest.session_name,
            input_filename=example.input_filename,
            request=preview_request,
            progress=WebRunProgress(
                total_steps=1 + chapter_count * 4,
                completed_steps=1 + chapter_count * 4,
                message="已加载预计算样例结果",
            ),
            input_path=str(preview_input_path),
            log_messages=[
                "已加载预计算样例结果",
                "当前展示直接复用样例已保存的分析、规划和续写产物，不消耗当前 endpoint / Key。",
            ],
        )
        with self._lock:
            self._runs[run_id] = run
            self._persist(run)

        self._populate_outputs(run_id, manifest)
        detail = self.get_run(run_id)
        self._update_run(
            run_id,
            progress=detail.progress.model_copy(update={"message": "已加载预计算样例结果"}),
            log_messages=[
                "已加载预计算样例结果",
                "当前展示直接复用样例已保存的分析、规划和续写产物，不消耗当前 endpoint / Key。",
            ],
        )
        return WebRunSummary.model_validate(self.get_run(run_id).model_dump(mode="json"))

    def start_example_run(
        self,
        *,
        example_id: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ) -> WebRunSummary:
        example = self._get_builtin_example(example_id)

        saved_path, suggested_name = self.save_uploaded_text(
            example.input_filename,
            self._example_text(example_id).encode("utf-8"),
        )
        session_name = request.session_name
        if not session_name and not example.preview_session_name:
            session_name = f"{suggested_name}-demo"
        request_payload = request.model_copy(
            update={
                "session_name": session_name,
                "goal_hint": request.goal_hint or self._example_goal_hint(example_id),
            }
        )
        return self.start_run(
            input_path=saved_path,
            input_filename=example.input_filename,
            request=request_payload,
            runtime_api_override=runtime_api_override,
        )

    @staticmethod
    def _example_goal_hint(example_id: str) -> str | None:
        example = BUILT_IN_EXAMPLES.get(example_id)
        if example is not None:
            return example.recommended_goal_hint
        return None

    def _settings_for_request(
        self,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ) -> AppSettings:
        run_settings = self.settings.model_copy(deep=True)
        model_updates = {
            "style_model": request.style_model,
            "plot_model": request.plot_model,
            "draft_model": request.draft_model,
            "quality_model": request.quality_model,
            "lightrag_model_name": request.lightrag_model_name,
        }
        for field_name, field_value in model_updates.items():
            if field_value and field_value.strip():
                setattr(run_settings.models, field_name, field_value.strip())
        if runtime_api_override is not None:
            if runtime_api_override.api_base_url and runtime_api_override.api_base_url.strip():
                endpoint = runtime_api_override.api_base_url.strip()
                if endpoint.rstrip("/") != (run_settings.runtime_api_base_url or "").rstrip("/"):
                    run_settings.runtime_api_key = None
                run_settings.runtime_api_base_url = endpoint
            if runtime_api_override.api_key and runtime_api_override.api_key.strip():
                run_settings.runtime_api_key = runtime_api_override.api_key.strip()
            if runtime_api_override.wire_api:
                run_settings.runtime_wire_api = runtime_api_override.wire_api
        return run_settings

    @staticmethod
    def _connection_digest(run_id: str, settings: AppSettings, override: WebRuntimeApiOverride) -> str:
        connection_salt = digest_payload({
            "run": run_id,
            "endpoint": (settings.runtime_api_base_url or "").rstrip("/"),
            "provider_base": "" if settings.runtime_api_base_url else settings.models.deepseek_base_url,
            "wire_api": settings.runtime_wire_api,
            "models": [settings.models.style_model, settings.models.plot_model,
                       settings.models.draft_model, settings.models.quality_model],
        })
        return hashlib.scrypt(
            (override.api_key or "").strip().encode(), salt=bytes.fromhex(connection_salt),
            n=2**14, r=8, p=1,
        ).hex()

    def _revival_settings(
        self, run: WebRunDetail, supplied: WebRuntimeApiOverride | None,
    ) -> AppSettings:
        if not run.requires_runtime_connection:
            return self._settings_for_request(run.request)
        if supplied is not None:
            settings = self._settings_for_request(run.request, supplied)
            if hmac.compare_digest(self._connection_digest(run.id, settings, supplied), run.temporary_connection_digest):
                return settings
        raise ApiError(
            "请在模型设置中填写此任务原来的 Endpoint、Key 和接口协议，再回来继续。",
            403, "Connection Required",
        )

    def start_run(
        self,
        *,
        input_path: Path,
        input_filename: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ) -> WebRunSummary:
        run_id = uuid4().hex
        created_at = datetime.now(timezone.utc)
        session_name = request.session_name or f"{self._slugify_session(Path(input_filename).stem)}-{created_at.strftime('%Y%m%d-%H%M%S')}"
        run = WebRunDetail(
            id=run_id,
            status="queued",
            owner_pid=os.getpid(),
            created_at=created_at,
            updated_at=created_at,
            session_name=session_name,
            input_filename=input_filename,
            request=request,
            progress=WebRunProgress(total_steps=1 + request.chapters * 4, completed_steps=0),
            input_path=str(input_path),
            log_messages=["任务已创建，等待执行"],
        )
        with self._lock:
            self._runs[run_id] = run
            self._persist(run)

        run_settings = self._settings_for_request(request, runtime_api_override)
        try:
            self._schedule_run(run_id, run_settings)
        except Exception as exc:
            self._update_run(
                run_id,
                status="failed",
                error_message=f"任务调度失败：{exc}",
                progress=run.progress.model_copy(update={"message": "运行失败"}),
            )
        return WebRunSummary.model_validate(run.model_dump(mode="json"))

    def start_revival_analysis_run(
        self,
        *,
        input_path: Path,
        input_filename: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ) -> WebRunSummary:
        run_id = uuid4().hex
        run_settings = self._settings_for_request(request, runtime_api_override)
        connection_digest = None
        if runtime_api_override and (
            runtime_api_override.api_base_url or runtime_api_override.api_key
            or run_settings.runtime_wire_api != self.settings.runtime_wire_api
        ):
            connection_digest = self._connection_digest(run_id, run_settings, runtime_api_override)
        created_at = datetime.now(timezone.utc)
        session_name = request.session_name or f"{self._slugify_session(Path(input_filename).stem)}-{created_at.strftime('%Y%m%d-%H%M%S')}"
        run = WebRunDetail(
            id=run_id,
            status="queued",
            owner_pid=os.getpid(),
            created_at=created_at,
            updated_at=created_at,
            session_name=session_name,
            input_filename=input_filename,
            request=request.model_copy(update={"chapters": 1}),
            temporary_connection_digest=connection_digest,
            progress=WebRunProgress(total_steps=4, completed_steps=0),
            input_path=str(input_path),
            log_messages=["复活分析任务已创建，等待执行"],
        )
        with self._lock:
            self._runs[run_id] = run
            self._persist(run)

        try:
            self._schedule_revival_analysis(run_id, run_settings)
        except Exception as exc:
            self._update_run(
                run_id,
                status="failed",
                error_message=f"任务调度失败：{exc}",
                progress=run.progress.model_copy(update={"message": "运行失败"}),
            )
        return WebRunSummary.model_validate(run.model_dump(mode="json"))

    def start_theater_run(
        self,
        *,
        input_path: Path,
        input_filename: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ) -> WebRunSummary:
        """Create a unified Studio run ready immediately for Interactive Theater branching."""
        run_id = uuid4().hex
        run_settings = self._settings_for_request(request, runtime_api_override)
        connection_digest = None
        if runtime_api_override and (
            runtime_api_override.api_base_url
            or runtime_api_override.api_key
            or run_settings.runtime_wire_api != self.settings.runtime_wire_api
        ):
            connection_digest = self._connection_digest(run_id, run_settings, runtime_api_override)
        created_at = datetime.now(timezone.utc)
        session_name = request.session_name or f"{self._slugify_session(Path(input_filename).stem)}-{created_at.strftime('%Y%m%d-%H%M%S')}"
        source_text = input_path.read_text(encoding="utf-8", errors="replace").strip()
        preview_excerpt = source_text[-1400:].strip() if len(source_text) > 1400 else source_text
        run = WebRunDetail(
            id=run_id,
            status="completed",
            owner_pid=os.getpid(),
            created_at=created_at,
            updated_at=created_at,
            session_name=session_name,
            input_filename=input_filename,
            request=request.model_copy(update={"chapters": max(1, request.chapters)}),
            temporary_connection_digest=connection_digest,
            progress=WebRunProgress(
                total_steps=1,
                completed_steps=1,
                message="已导入原稿并初始化互动影游分支树",
            ),
            input_path=str(input_path),
            latest_source_preview=preview_excerpt,
            latest_chapter_goal=request.goal_hint or "在互动剧场中选择或自由推演下一幕分支",
            log_messages=["原稿已导入统一工作台，已初始化互动影游剧情树（可随时与自动续写互切）"],
        )
        with self._lock:
            self._runs[run_id] = run
            self._persist(run)

        # Immediately initialize story_tree.json so /studio/theater opens straight onto the stage.
        self.get_story_tree(run_id)
        return WebRunSummary.model_validate(self.get_run(run_id).model_dump(mode="json"))

    def _schedule_revival_analysis(self, run_id: str, run_settings: AppSettings | None = None) -> None:
        loop = self._ensure_async_runtime()
        future = asyncio.run_coroutine_threadsafe(
            self._run_revival_analysis_async(run_id, run_settings),
            loop,
        )
        with self._runtime_lock:
            self._async_futures[run_id] = future

        def _cleanup(completed: ConcurrentFuture[None]) -> None:
            with self._runtime_lock:
                self._async_futures.pop(run_id, None)
            try:
                completed.result()
            except Exception as exc:
                current = self._runs.get(run_id)
                if current and current.status in {"queued", "running", "analyzing"}:
                    self._update_run(
                        run_id,
                        status="failed",
                        error_message=str(exc),
                        progress=current.progress.model_copy(update={"message": "运行失败"}),
                    )

        future.add_done_callback(_cleanup)

    def _schedule_revival_generation(
        self,
        run_id: str,
        run_settings: AppSettings | None = None,
        revision_notes: list[str] | None = None,
    ) -> None:
        loop = self._ensure_async_runtime()
        future = asyncio.run_coroutine_threadsafe(
            self._run_revival_generation_async(run_id, run_settings, revision_notes),
            loop,
        )
        with self._runtime_lock:
            self._async_futures[run_id] = future

        def _cleanup(completed: ConcurrentFuture[None]) -> None:
            with self._runtime_lock:
                self._async_futures.pop(run_id, None)
            try:
                completed.result()
            except Exception as exc:
                current = self._runs.get(run_id)
                if current and current.status in {"queued", "running", "generating"}:
                    self._update_run(
                        run_id,
                        status="failed",
                        error_message=str(exc),
                        progress=current.progress.model_copy(update={"message": "运行失败"}),
                    )

        future.add_done_callback(_cleanup)

    def _update_run(self, run_id: str, **changes) -> None:
        with self._lock:
            current = self._runs[run_id]
            updated = current.model_copy(update={**changes, "updated_at": datetime.now(timezone.utc)})
            self._runs[run_id] = updated
            self._persist(updated)

    def _append_log(self, run_id: str, message: str) -> None:
        with self._lock:
            current = self._runs[run_id]
            progress = current.progress.model_copy(
                update={
                    "completed_steps": min(max(current.progress.total_steps - 1, 0), current.progress.completed_steps + 1),
                    "message": message,
                }
            )
            logs = [*current.log_messages, message][-50:]
            updated = current.model_copy(
                update={
                    "progress": progress,
                    "log_messages": logs,
                    "status": "running" if current.status == "queued" else current.status,
                    "updated_at": datetime.now(timezone.utc),
                }
            )
            self._runs[run_id] = updated
            self._persist(updated)

    @staticmethod
    def _chapter_summaries(manifest: PipelineRunResult) -> list[WebChapterSummary]:
        return [
            WebChapterSummary(
                chapter_number=item.chapter_number,
                status=item.status,
                chapter_goal=item.chapter_goal,
                output_path=item.output_path,
                quality_verdict=item.quality_report.verdict if item.quality_report else None,
                quality_score=item.quality_report.score if item.quality_report else None,
                consistency_passed=item.consistency_report.passed if item.consistency_report else None,
                elapsed_seconds=item.elapsed_seconds,
            )
            for item in manifest.chapters
        ]

    @staticmethod
    def _load_json_model(path: Path, model_cls):
        if not path.exists():
            return None
        return model_cls.model_validate_json(path.read_text(encoding="utf-8"))

    def _load_or_build_trust_report(
        self,
        *,
        session_dir: Path,
        manifest: PipelineRunResult | None = None,
    ) -> RevivalTrustReport | None:
        report_path = session_dir / "trust_report.json"
        report = self._load_json_model(report_path, RevivalTrustReport)
        if isinstance(report, RevivalTrustReport):
            return report
        diagnosis = self._load_json_model(session_dir / "revival_diagnosis.json", RevivalDiagnosis)
        blind_judge_report = self._load_json_model(session_dir / "blind_judge_report.json", BlindJudgeReport)
        blind_challenge = self._load_json_model(session_dir / "blind_challenge.json", BlindChallenge)
        if manifest is None and not any([diagnosis, blind_judge_report, blind_challenge]):
            return None
        return self._trust_report_builder.build(
            manifest=manifest,
            diagnosis=diagnosis if isinstance(diagnosis, RevivalDiagnosis) else None,
            blind_judge_report=blind_judge_report
            if isinstance(blind_judge_report, BlindJudgeReport)
            else None,
            blind_challenge=blind_challenge if isinstance(blind_challenge, BlindChallenge) else None,
        )

    def _write_failure_trust_report(
        self,
        *,
        run: WebRunDetail,
        message: str,
    ) -> tuple[RevivalTrustReport, Path]:
        session_dir = self.settings.sessions_dir / run.session_name
        session_dir.mkdir(parents=True, exist_ok=True)
        revision_notes = [
            *(run.trust_report.revision_notes if run.trust_report else []),
            "不要沿用失败产物。",
            "先查看运行日志和错误信息，修复生成链路后重新生成章节。",
        ]
        report = RevivalTrustReport(
            status="fail",
            summary="章节生成失败，可信评审不能交付。",
            checks=[
                RevivalTrustCheck(
                    id="generation_error",
                    label="生成失败",
                    status="fail",
                    evidence=[message],
                    expected="Revival 生成链路完成并进入可信报告。",
                    observed=message,
                    source="web_run_manager",
                    recommended_action="查看运行日志和错误信息，修复后重新生成。",
                )
            ],
            recommended_actions=["查看运行日志和错误信息，修复后重新生成。"],
            revision_notes=list(dict.fromkeys(note for note in revision_notes if note)),
            generated_at=datetime.now(timezone.utc),
            chapter_number=run.request.start_chapter,
        )
        path = session_dir / "trust_report.json"
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return report, path

    def _populate_outputs(self, run_id: str, result: PipelineRunResult) -> None:
        current_run = self.get_run(run_id)
        snapshot_path = Path(result.stage1_snapshot_path)
        session_dir = self.settings.sessions_dir / result.session_name
        snapshot = self._load_json_model(snapshot_path, ExtractionSnapshot)
        world_model = self._load_json_model(session_dir / "world_model.json", WorldModel)
        lorebook = self._load_json_model(session_dir / "lorebook.json", LorebookBundle)
        work_skill = self._load_json_model(session_dir / "work_skill.json", WorkSkill)
        arc_options = self._load_json_model(session_dir / "arc_options.json", DirectorArcOptions)
        selected_arc = self._load_json_model(session_dir / "selected_arc.json", SelectedArc)
        director_constraints = self._load_json_model(
            session_dir / "director_constraints.json",
            DirectorIntentTranslation,
        )
        revival_diagnosis = self._load_json_model(session_dir / "revival_diagnosis.json", RevivalDiagnosis)
        blind_challenge = self._load_json_model(session_dir / "blind_challenge.json", BlindChallenge)
        selected_references_bundle = self._load_json_model(
            session_dir / "selected_references.json",
            _ReferenceProfileBundle,
        )
        arc_outlines = [
            ArcOutline.model_validate_json(path.read_text(encoding="utf-8")).model_dump(mode="json")
            for path in sorted((session_dir / "arcs").glob("*.json"))
        ]
        manifest_path = self.settings.sessions_dir / result.session_name / "run_manifest.json"
        manifest = None
        if manifest_path.exists():
            try:
                manifest = _lazy("PipelineRunResult").model_validate_json(
                    manifest_path.read_text(encoding="utf-8")
                )
            except Exception:
                manifest = None
        trust_report = self._load_or_build_trust_report(
            session_dir=session_dir,
            manifest=manifest or result,
        )
        previous_trust_report = self._load_json_model(
            session_dir / "previous_trust_report.json",
            RevivalTrustReport,
        )
        if not isinstance(previous_trust_report, RevivalTrustReport):
            previous_trust_report = current_run.previous_trust_report
        latest_output_path = next(
            (
                Path(item.output_path)
                for item in reversed(result.chapters)
                if item.output_path
            ),
            None,
        )
        latest_output_preview = None
        if latest_output_path is not None and latest_output_path.exists():
            latest_output_preview = latest_output_path.read_text(encoding="utf-8")[:6000]

        latest_quality = None
        latest_consistency = None
        latest_chapter_goal = None
        latest_source_preview_label = None
        latest_source_preview = None
        latest_skeleton_path = None
        latest_brief = None
        latest_brief_path = None
        latest_evaluation = None
        latest_evaluation_path = None
        latest_skeleton_candidate_paths: list[str] = []
        latest_draft_candidate_paths: list[str] = []
        latest_draft_path = None
        latest_output_string = str(latest_output_path) if latest_output_path is not None else None
        chapter_source = manifest.chapters if manifest else result.chapters
        if chapter_source:
            last = chapter_source[-1]
            latest_quality = last.quality_report.model_dump(mode="json") if last.quality_report else None
            latest_consistency = (
                last.consistency_report.model_dump(mode="json")
                if last.consistency_report
                else None
            )
            latest_chapter_goal = last.chapter_goal
            latest_skeleton_path = last.skeleton_path
            latest_draft_path = last.draft_path
            latest_brief_path = session_dir / f"chapter_{last.chapter_number}_brief.json"
            latest_evaluation_path = session_dir / f"chapter_{last.chapter_number}_evaluation.json"
            latest_brief_model = self._load_json_model(latest_brief_path, ChapterBrief)
            latest_evaluation_model = self._load_json_model(
                latest_evaluation_path,
                ChapterEvaluation,
            )
            latest_skeleton_candidate_paths = [
                str(path)
                for path in sorted(
                    (session_dir / "candidates").glob(
                        f"chapter_{last.chapter_number}_skeleton_candidate_*.json"
                    )
                )
            ]
            latest_draft_candidate_paths = [
                str(path)
                for path in sorted(
                    (session_dir / "candidates").glob(
                        f"chapter_{last.chapter_number}_draft_candidate_*.md"
                    )
                )
            ]
            latest_brief = (
                latest_brief_model.model_dump(mode="json") if latest_brief_model else None
            )
            latest_evaluation = (
                latest_evaluation_model.model_dump(mode="json")
                if latest_evaluation_model
                else None
            )
            previous_output_path = next(
                (
                    Path(item.output_path)
                    for item in reversed(chapter_source[:-1])
                    if getattr(item, "output_path", None)
                ),
                None,
            )
            if previous_output_path is not None and previous_output_path.exists():
                latest_source_preview_label = "上文衔接"
                latest_source_preview = self._excerpt_text(
                    previous_output_path.read_text(encoding="utf-8"),
                    take="tail",
                    max_blocks=5,
                    max_chars=1600,
                )
            elif current_run.input_path:
                input_path = Path(current_run.input_path)
                if input_path.exists():
                    latest_source_preview_label = "原文断点"
                    latest_source_preview = self._excerpt_text(
                        input_path.read_text(encoding="utf-8"),
                        take="tail",
                        max_blocks=5,
                        max_chars=1600,
                    )

        unresolved_threads_path = self.settings.sessions_dir / result.session_name / "unresolved_threads.json"
        unresolved_threads: list[StoryThread] = []
        if unresolved_threads_path.exists():
            payload = json.loads(unresolved_threads_path.read_text(encoding="utf-8"))
            unresolved_threads = [
                StoryThread.model_validate(item) for item in payload.get("threads", [])
            ]

        story_graph_path = self.settings.sessions_dir / result.session_name / "story_graph.mmd"
        chapter_summaries = self._chapter_summaries(manifest or result)
        run_status = getattr(result, "status", "completed")
        if run_status not in {"completed", "completed_with_warnings", "failed"}:
            run_status = "completed"
        latest_summary = chapter_summaries[-1] if chapter_summaries else None
        candidate = None
        failure = None
        if run_status == "failed" and result.chapters:
            last_result = result.chapters[-1]
            failure = {
                "failed_blind_judge": "盲测识别出了续写片段",
                "failed_clean_prose": "正文未通过文本检查",
            }.get(last_result.status)
            if failure:
                if last_result.status == "failed_clean_prose":
                    blind_challenge = None
                candidate = self._read_candidate(result.session_name, last_result.chapter_number)
                failure += "，可查看候选稿并修订。" if candidate else "。"
                latest_evaluation = None
                latest_evaluation_path = None
        metrics = WebRunMetrics(
            total_calls=(manifest.total_usage.calls if manifest else result.total_usage.calls),
            total_tokens=(manifest.total_usage.total_tokens if manifest else result.total_usage.total_tokens),
            total_cost_usd=(
                manifest.total_usage.total_cost_usd if manifest else result.total_usage.total_cost_usd
            ),
            chapter_count=len(chapter_summaries),
            completed_chapters=len(
                [
                    item
                    for item in chapter_summaries
                    if item.status.startswith("completed") or item.status == "skipped_existing_output"
                ]
            ),
            latest_chapter_number=(latest_summary.chapter_number if latest_summary else None),
            latest_chapter_status=(latest_summary.status if latest_summary else None),
            latest_elapsed_seconds=(latest_summary.elapsed_seconds if latest_summary else None),
            latest_quality_score=(latest_summary.quality_score if latest_summary else None),
            latest_quality_verdict=(latest_summary.quality_verdict if latest_summary else None),
            consistency_passed=(latest_summary.consistency_passed if latest_summary else None),
        )

        self._update_run(
            run_id,
            status=run_status,
            error_message=failure,
            progress=current_run.progress.model_copy(
                update={
                    "completed_steps": current_run.progress.total_steps,
                    "message": failure or "运行完成",
                }
            ),
            manifest_path=str(manifest_path),
            stage1_snapshot_path=result.stage1_snapshot_path,
            output_paths=[item.output_path for item in result.chapters if item.output_path],
            style_profile=snapshot.style_profile.model_dump(mode="json") if snapshot else None,
            story_state=snapshot.story_state.model_dump(mode="json") if snapshot else None,
            world_model=world_model.model_dump(mode="json") if world_model else None,
            lorebook=lorebook.model_dump(mode="json") if lorebook else None,
            work_skill=work_skill,
            arc_options=arc_options,
            arc_options_digest=self._arc_options_digest(arc_options) if arc_options else None,
            selected_arc=selected_arc,
            director_constraints=director_constraints,
            revival_diagnosis=revival_diagnosis,
            trust_report=trust_report,
            previous_trust_report=previous_trust_report,
            blind_challenge=WebBlindChallenge.from_internal(blind_challenge),
            selected_references=[
                item.model_dump(mode="json")
                for item in (selected_references_bundle.profiles if selected_references_bundle else [])
            ],
            arc_outlines=arc_outlines,
            latest_chapter_brief=latest_brief,
            latest_chapter_evaluation=latest_evaluation,
            latest_skeleton_candidate_paths=latest_skeleton_candidate_paths,
            latest_draft_candidate_paths=latest_draft_candidate_paths,
            latest_source_preview_label=latest_source_preview_label,
            latest_source_preview=latest_source_preview,
            latest_output_preview=latest_output_preview,
            latest_candidate_preview=candidate[:6000] if candidate else None,
            latest_quality_report=latest_quality,
            latest_consistency_report=latest_consistency,
            latest_chapter_goal=latest_chapter_goal,
            unresolved_threads=unresolved_threads,
            artifact_paths=WebRunArtifactPaths(
                manifest=str(manifest_path),
                stage1_snapshot=result.stage1_snapshot_path,
                world_model=str(session_dir / "world_model.json") if (session_dir / "world_model.json").exists() else None,
                lorebook=str(session_dir / "lorebook.json") if (session_dir / "lorebook.json").exists() else None,
                selected_references=(
                    str(session_dir / "selected_references.json")
                    if (session_dir / "selected_references.json").exists()
                    else None
                ),
                revival_workspace=(
                    str(session_dir / "revival_workspace.json")
                    if (session_dir / "revival_workspace.json").exists()
                    else None
                ),
                work_skill=str(session_dir / "work_skill.json") if (session_dir / "work_skill.json").exists() else None,
                arc_options=str(session_dir / "arc_options.json") if (session_dir / "arc_options.json").exists() else None,
                selected_arc=str(session_dir / "selected_arc.json") if (session_dir / "selected_arc.json").exists() else None,
                director_constraints=(
                    str(session_dir / "director_constraints.json")
                    if (session_dir / "director_constraints.json").exists()
                    else None
                ),
                revival_diagnosis=(
                    str(session_dir / "revival_diagnosis.json")
                    if (session_dir / "revival_diagnosis.json").exists()
                    else None
                ),
                trust_report=(
                    str(session_dir / "trust_report.json")
                    if (session_dir / "trust_report.json").exists()
                    else None
                ),
                previous_trust_report=(
                    str(session_dir / "previous_trust_report.json")
                    if (session_dir / "previous_trust_report.json").exists()
                    else None
                ),
                blind_challenge=(
                    str(session_dir / "blind_challenge.json")
                    if blind_challenge
                    else None
                ),
                latest_skeleton=latest_skeleton_path,
                latest_chapter_brief=str(latest_brief_path) if latest_brief_path and latest_brief_path.exists() else None,
                latest_chapter_evaluation=(
                    str(latest_evaluation_path)
                    if latest_evaluation_path and latest_evaluation_path.exists()
                    else None
                ),
                latest_draft=latest_draft_path,
                latest_output=latest_output_string,
                story_graph=str(story_graph_path) if story_graph_path.exists() else None,
            ),
            metrics=metrics,
            chapter_summaries=chapter_summaries,
        )

    def _populate_revival_analysis_outputs(
        self,
        run_id: str,
        result: RevivalAnalysisResult,
    ) -> None:
        session_dir = self.settings.sessions_dir / result.session_name
        snapshot_path = Path(result.stage1_snapshot_path)
        snapshot = self._load_json_model(snapshot_path, ExtractionSnapshot)
        world_model = self._load_json_model(session_dir / "world_model.json", WorldModel)
        lorebook = self._load_json_model(session_dir / "lorebook.json", LorebookBundle)
        work_skill = self._load_json_model(session_dir / "work_skill.json", WorkSkill)
        arc_options = self._load_json_model(session_dir / "arc_options.json", DirectorArcOptions)
        director_constraints = self._load_json_model(
            session_dir / "director_constraints.json",
            DirectorIntentTranslation,
        )
        trust_report = self._load_or_build_trust_report(session_dir=session_dir)
        previous_trust_report = self._load_json_model(
            session_dir / "previous_trust_report.json",
            RevivalTrustReport,
        )
        selected_references_bundle = self._load_json_model(
            session_dir / "selected_references.json",
            _ReferenceProfileBundle,
        )
        self._update_run(
            run_id,
            status="awaiting_arc_selection",
            progress=self.get_run(run_id).progress.model_copy(
                update={
                    "completed_steps": self.get_run(run_id).progress.total_steps,
                    "message": "请选择人物走向",
                }
            ),
            stage1_snapshot_path=result.stage1_snapshot_path,
            style_profile=snapshot.style_profile.model_dump(mode="json") if snapshot else None,
            story_state=snapshot.story_state.model_dump(mode="json") if snapshot else None,
            world_model=world_model.model_dump(mode="json") if world_model else None,
            lorebook=lorebook.model_dump(mode="json") if lorebook else None,
            work_skill=work_skill,
            arc_options=arc_options,
            arc_options_digest=self._arc_options_digest(arc_options) if arc_options else None,
            director_constraints=director_constraints,
            trust_report=trust_report,
            previous_trust_report=(
                previous_trust_report
                if isinstance(previous_trust_report, RevivalTrustReport)
                else None
            ),
            selected_references=[
                item.model_dump(mode="json")
                for item in (selected_references_bundle.profiles if selected_references_bundle else [])
            ],
            artifact_paths=WebRunArtifactPaths(
                stage1_snapshot=result.stage1_snapshot_path,
                world_model=str(session_dir / "world_model.json") if (session_dir / "world_model.json").exists() else None,
                lorebook=str(session_dir / "lorebook.json") if (session_dir / "lorebook.json").exists() else None,
                selected_references=(
                    str(session_dir / "selected_references.json")
                    if (session_dir / "selected_references.json").exists()
                    else None
                ),
                revival_workspace=(
                    str(session_dir / "revival_workspace.json")
                    if (session_dir / "revival_workspace.json").exists()
                    else None
                ),
                work_skill=str(session_dir / "work_skill.json") if (session_dir / "work_skill.json").exists() else None,
                arc_options=str(session_dir / "arc_options.json") if (session_dir / "arc_options.json").exists() else None,
                director_constraints=(
                    str(session_dir / "director_constraints.json")
                    if (session_dir / "director_constraints.json").exists()
                    else None
                ),
                trust_report=(
                    str(session_dir / "trust_report.json")
                    if (session_dir / "trust_report.json").exists()
                    else None
                ),
                previous_trust_report=(
                    str(session_dir / "previous_trust_report.json")
                    if (session_dir / "previous_trust_report.json").exists()
                    else None
                ),
            ),
            metrics=WebRunMetrics(
                total_calls=result.total_usage.calls,
                total_tokens=result.total_usage.total_tokens,
                total_cost_usd=result.total_usage.total_cost_usd,
            ),
        )

    def select_revival_arc(
        self,
        run_id: str,
        request: WebArcSelectionRequest,
    ) -> WebRunSummary:
        current = self.get_run(run_id)
        if current.status == "generating":
            selected_arc = self._load_json_model(
                self.settings.sessions_dir / current.session_name / "selected_arc.json",
                SelectedArc,
            )
            if isinstance(selected_arc, SelectedArc) and selected_arc.selected_option_id == request.selected_option_id:
                return WebRunSummary.model_validate(current.model_dump(mode="json"))
            raise ApiError("章节已开始生成，不能改选人物走向。", 409, "Conflict")
        if current.status not in {"awaiting_arc_selection", "failed"}:
            raise ApiError("当前任务还不能选择人物走向。", 409, "Conflict")

        session_dir = self.settings.sessions_dir / current.session_name
        arc_options = self._load_json_model(session_dir / "arc_options.json", DirectorArcOptions)
        if not isinstance(arc_options, DirectorArcOptions):
            raise ApiError("当前任务没有可选择的人物走向，请先重新分析。", 404, "Not Found")
        digest = self._arc_options_digest(arc_options)
        if request.arc_options_digest and request.arc_options_digest != digest:
            raise ApiError("人物走向选项已过期，请重新分析。", 409, "Conflict")
        selected_option = next(
            (option for option in arc_options.options if option.id == request.selected_option_id),
            None,
        )
        if selected_option is None:
            raise ApiError("找不到对应的人物走向。", 422, "Invalid Input")
        run_settings = self._revival_settings(current, request.runtime_connection)
        director_constraints = request.director_constraints
        if director_constraints is not None:
            director_constraints = DirectorIntentInternalizer.mark_user_edited(director_constraints)
        else:
            loaded_constraints = self._load_json_model(
                session_dir / "director_constraints.json",
                DirectorIntentTranslation,
            )
            director_constraints = (
                loaded_constraints
                if isinstance(loaded_constraints, DirectorIntentTranslation)
                else DirectorIntentInternalizer.fallback(
                    raw_intent=current.request.goal_hint or request.user_note,
                    work_skill=current.work_skill,
                    selected_option=selected_option,
                    warning="选择人物走向时未找到导演约束，已使用规则兜底。",
                )
            )
        director_constraints_path = session_dir / "director_constraints.json"
        director_constraints_path.write_text(
            director_constraints.model_dump_json(indent=2),
            encoding="utf-8",
        )

        selected_arc = SelectedArc(
            selected_option_id=selected_option.id,
            selected_at=datetime.now(timezone.utc),
            arc_options_digest=digest,
            user_note=request.user_note.strip(),
            locked_constraints=[
                *selected_option.must_happen,
                *selected_option.must_not_break,
                *director_constraints.internalized_actions,
                *director_constraints.scene_constraints,
            ],
            director_constraints=director_constraints,
        )
        selected_arc_path = session_dir / "selected_arc.json"
        selected_arc_path.write_text(selected_arc.model_dump_json(indent=2), encoding="utf-8")
        updated = current.model_copy(
            update={
                "status": "generating",
                "owner_pid": os.getpid(),
                "selected_arc": selected_arc,
                "error_message": None,
                "director_constraints": director_constraints,
                "artifact_paths": current.artifact_paths.model_copy(
                    update={
                        "selected_arc": str(selected_arc_path),
                        "director_constraints": str(director_constraints_path),
                    }
                ),
                "progress": current.progress.model_copy(
                    update={"completed_steps": 0, "message": "已选择人物走向，开始生成章节"}
                ),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        with self._lock:
            self._runs[run_id] = updated
            self._persist(updated)

        try:
            self._schedule_revival_generation(run_id, run_settings)
        except Exception as exc:
            self._update_run(
                run_id,
                status="failed",
                error_message=f"任务调度失败：{exc}",
                progress=updated.progress.model_copy(update={"message": "运行失败"}),
            )
        return WebRunSummary.model_validate(updated.model_dump(mode="json"))

    def save_trust_revision_notes(
        self,
        run_id: str,
        request: WebTrustRevisionNotesUpdate,
    ) -> WebRunDetail:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        trust_report = current.trust_report or self._load_or_build_trust_report(session_dir=session_dir)
        if not isinstance(trust_report, RevivalTrustReport):
            raise ApiError("当前任务还没有可信报告，生成章节后再保存修订提示。", 409, "Conflict")
        revision_notes = list(
            dict.fromkeys(note.strip() for note in request.revision_notes if note.strip())
        )
        updated_report = trust_report.model_copy(update={"revision_notes": revision_notes})
        trust_report_path = self._trust_report_path(current.session_name)
        trust_report_path.parent.mkdir(parents=True, exist_ok=True)
        trust_report_path.write_text(updated_report.model_dump_json(indent=2), encoding="utf-8")
        updated = current.model_copy(
            update={
                "trust_report": updated_report,
                "artifact_paths": current.artifact_paths.model_copy(
                    update={"trust_report": str(trust_report_path)}
                ),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        with self._lock:
            self._runs[run_id] = updated
            self._persist(updated)
        return updated

    def restart_revival_generation_from_revision_notes(
        self,
        run_id: str,
        request: WebTrustRevisionNotesUpdate,
    ) -> WebRunSummary:
        current = self.get_run(run_id)
        if current.status in {"queued", "running", "analyzing", "generating"}:
            raise ApiError("当前任务仍在运行，不能同时发起修订生成。", 409, "Conflict")
        session_dir = self._session_dir(current.session_name)
        session_dir.mkdir(parents=True, exist_ok=True)
        selected_arc = current.selected_arc or self._load_json_model(
            session_dir / "selected_arc.json",
            SelectedArc,
        )
        if not isinstance(selected_arc, SelectedArc):
            raise ApiError("当前任务还没有锁定人物走向，不能直接修订生成。", 409, "Conflict")
        trust_report = current.trust_report or self._load_or_build_trust_report(session_dir=session_dir)
        if not isinstance(trust_report, RevivalTrustReport):
            raise ApiError("当前任务还没有可信报告，生成章节后再发起修订。", 409, "Conflict")
        requested_notes = [note.strip() for note in request.revision_notes if note.strip()]
        revision_notes = list(dict.fromkeys(requested_notes or trust_report.revision_notes))
        if not revision_notes:
            raise ApiError("请先保存至少一条修订提示。", 422, "Invalid Input")

        run_settings = self._revival_settings(current, request.runtime_connection)
        selected_arc_path = session_dir / "selected_arc.json"
        if not selected_arc_path.exists():
            selected_arc_path.write_text(selected_arc.model_dump_json(indent=2), encoding="utf-8")
        trust_report_path = self._trust_report_path(current.session_name)
        previous_trust_report_path = self._previous_trust_report_path(current.session_name)
        updated_report = trust_report.model_copy(update={"revision_notes": revision_notes})
        previous_trust_report_path.write_text(updated_report.model_dump_json(indent=2), encoding="utf-8")
        trust_report_path.write_text(updated_report.model_dump_json(indent=2), encoding="utf-8")
        updated = current.model_copy(
            update={
                "status": "generating",
                "owner_pid": os.getpid(),
                "error_message": None,
                "selected_arc": selected_arc,
                "trust_report": updated_report,
                "previous_trust_report": updated_report,
                "artifact_paths": current.artifact_paths.model_copy(
                    update={
                        "selected_arc": str(selected_arc_path),
                        "trust_report": str(trust_report_path),
                        "previous_trust_report": str(previous_trust_report_path),
                    }
                ),
                "progress": current.progress.model_copy(
                    update={"completed_steps": 0, "message": "已保存修订提示，开始重新生成"}
                ),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        with self._lock:
            self._runs[run_id] = updated
            self._persist(updated)
        try:
            self._schedule_revival_generation(run_id, run_settings, revision_notes)
        except Exception as exc:
            self._update_run(
                run_id,
                status="failed",
                error_message=f"任务调度失败：{exc}",
                progress=updated.progress.model_copy(update={"message": "运行失败"}),
            )
        return WebRunSummary.model_validate(self.get_run(run_id).model_dump(mode="json"))

    def save_blind_challenge_rating(
        self,
        run_id: str,
        request: WebBlindChallengeRatingRequest,
    ) -> WebRunDetail:
        current = self.get_run(run_id)
        challenge_path = self.settings.sessions_dir / current.session_name / "blind_challenge.json"
        challenge = self._load_json_model(challenge_path, BlindChallenge)
        if not isinstance(challenge, BlindChallenge):
            raise ApiError("当前任务还没有可评分的盲测片段。", 404, "Not Found")
        updated_challenge = challenge.model_copy(
            update={
                "ratings": BlindChallengeRating(
                    voice_match_score=request.voice_match_score,
                    rhythm_match_score=request.rhythm_match_score,
                    character_voice_score=request.character_voice_score,
                    notes=request.notes.strip(),
                ),
                "rated_at": datetime.now(timezone.utc),
                "notes": request.notes.strip(),
            }
        )
        challenge_path.write_text(updated_challenge.model_dump_json(indent=2), encoding="utf-8")
        session_dir = self.settings.sessions_dir / current.session_name
        manifest = self._load_json_model(session_dir / "run_manifest.json", _lazy("PipelineRunResult"))
        trust_report = self._trust_report_builder.build(
            manifest=manifest,
            diagnosis=self._load_json_model(session_dir / "revival_diagnosis.json", RevivalDiagnosis),
            blind_judge_report=self._load_json_model(
                session_dir / "blind_judge_report.json",
                BlindJudgeReport,
            ),
            blind_challenge=updated_challenge,
        )
        if current.trust_report and current.trust_report.revision_notes:
            revision_notes = list(
                dict.fromkeys([*current.trust_report.revision_notes, *trust_report.revision_notes])
            )
            trust_report = trust_report.model_copy(update={"revision_notes": revision_notes})
        trust_report_path = session_dir / "trust_report.json"
        trust_report_path.write_text(trust_report.model_dump_json(indent=2), encoding="utf-8")
        updated = current.model_copy(
            update={
                "blind_challenge": WebBlindChallenge.from_internal(updated_challenge),
                "trust_report": trust_report,
                "artifact_paths": current.artifact_paths.model_copy(
                    update={
                        "blind_challenge": str(challenge_path),
                        "trust_report": str(trust_report_path),
                    }
                ),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        with self._lock:
            self._runs[run_id] = updated
            self._persist(updated)
        return updated

    async def _run_pipeline_async(
        self,
        run_id: str,
        run_settings: AppSettings | None = None,
    ) -> None:
        current = self.get_run(run_id)
        orchestrator = _lazy("TaiJianOrchestrator")(run_settings or self._settings_for_request(current.request))

        try:
            self._append_log(run_id, "任务开始执行")
            result: PipelineRunResult = await orchestrator.run(
                input_path=Path(current.input_path or ""),
                chapters=current.request.chapters,
                session_name=current.session_name,
                goal_hint=current.request.goal_hint,
                planning_mode=current.request.planning_mode,
                new_character_budget=current.request.new_character_budget,
                new_location_budget=current.request.new_location_budget,
                new_faction_budget=current.request.new_faction_budget,
                skeleton_candidates=current.request.skeleton_candidates,
                draft_candidates=current.request.draft_candidates,
                use_existing_index=current.request.use_existing_index,
                overwrite=current.request.overwrite,
                start_chapter=current.request.start_chapter,
                progress_callback=lambda message: self._append_log(run_id, message),
            )
            self._populate_outputs(run_id, result)
        except Exception as exc:
            current_after_error = self.get_run(run_id)
            trust_report, trust_report_path = self._write_failure_trust_report(
                run=current_after_error,
                message=str(exc),
            )
            self._update_run(
                run_id,
                status="failed",
                error_message=str(exc),
                trust_report=trust_report,
                artifact_paths=current_after_error.artifact_paths.model_copy(
                    update={"trust_report": str(trust_report_path)}
                ),
                progress=current_after_error.progress.model_copy(update={"message": "运行失败"}),
            )

    async def _run_revival_analysis_async(
        self,
        run_id: str,
        run_settings: AppSettings | None = None,
    ) -> None:
        current = self.get_run(run_id)
        orchestrator = _lazy("TaiJianOrchestrator")(run_settings or self._settings_for_request(current.request))

        try:
            self._update_run(
                run_id,
                status="analyzing",
                progress=current.progress.model_copy(
                    update={"completed_steps": 1, "message": "正在分析原著"}
                ),
            )
            result = await orchestrator.prepare_revival_analysis(
                input_path=Path(current.input_path or ""),
                session_name=current.session_name,
                goal_hint=current.request.goal_hint,
                planning_mode=current.request.planning_mode,
                new_character_budget=current.request.new_character_budget,
                new_location_budget=current.request.new_location_budget,
                new_faction_budget=current.request.new_faction_budget,
                use_existing_index=current.request.use_existing_index,
                start_chapter=current.request.start_chapter,
                progress_callback=lambda message: self._append_log(run_id, message),
            )
            self._populate_revival_analysis_outputs(run_id, result)
        except Exception as exc:
            current_after_error = self.get_run(run_id)
            trust_report, trust_report_path = self._write_failure_trust_report(
                run=current_after_error,
                message=str(exc),
            )
            self._update_run(
                run_id,
                status="failed",
                error_message=str(exc),
                trust_report=trust_report,
                artifact_paths=current_after_error.artifact_paths.model_copy(
                    update={"trust_report": str(trust_report_path)}
                ),
                progress=current_after_error.progress.model_copy(update={"message": "运行失败"}),
            )

    async def _run_revival_generation_async(
        self,
        run_id: str,
        run_settings: AppSettings | None = None,
        revision_notes: list[str] | None = None,
    ) -> None:
        current = self.get_run(run_id)
        orchestrator = _lazy("TaiJianOrchestrator")(run_settings or self._settings_for_request(current.request))

        try:
            self._update_run(
                run_id,
                status="generating",
                progress=current.progress.model_copy(
                    update={"completed_steps": 1, "message": "正在按所选走向生成章节"}
                ),
            )
            result = await orchestrator.run_revival_generation(
                input_path=Path(current.input_path or ""),
                session_name=current.session_name,
                goal_hint=current.request.goal_hint,
                planning_mode=current.request.planning_mode,
                new_character_budget=current.request.new_character_budget,
                new_location_budget=current.request.new_location_budget,
                new_faction_budget=current.request.new_faction_budget,
                skeleton_candidates=current.request.skeleton_candidates,
                draft_candidates=current.request.draft_candidates,
                use_existing_index=True,
                overwrite=current.request.overwrite,
                start_chapter=current.request.start_chapter,
                revision_notes=revision_notes,
                progress_callback=lambda message: self._append_log(run_id, message),
            )
            self._populate_outputs(run_id, result)
        except Exception as exc:
            current_after_error = self.get_run(run_id)
            trust_report, trust_report_path = self._write_failure_trust_report(
                run=current_after_error,
                message=str(exc),
            )
            self._update_run(
                run_id,
                status="failed",
                error_message=str(exc),
                trust_report=trust_report,
                artifact_paths=current_after_error.artifact_paths.model_copy(
                    update={"trust_report": str(trust_report_path)}
                ),
                progress=current_after_error.progress.model_copy(update={"message": "运行失败"}),
            )


    def _media_dir(self, session_name: str) -> Path:
        return self._session_dir(session_name) / "media"

    def _media_url(self, run_id: str, filename: str) -> str:
        return f"/api/runs/{run_id}/media/{filename}"

    def _sync_sample_tree_visuals(self, run_id: str, session_dir: Path, tree: StoryTree) -> StoryTree:
        media_dir = session_dir / "media"
        engine = MediaGenerationEngine(self.settings)
        changed = False
        for node_id, node in tree.nodes.items():
            if node.media.image_url and node.media.image_url.startswith("/static/"):
                continue
            if node.media.image_filename and (media_dir / node.media.image_filename).is_file():
                expected_url = self._media_url(run_id, node.media.image_filename)
                if node.media.image_url != expected_url:
                    node.media.image_url = expected_url
                    changed = True
                continue
            prompt = VisualPromptComposer.compose_scene_prompt(
                visual_bible=tree.visual_bible,
                work_title=tree.work_title,
                node_title=node.title,
                scene_text=node.summary or node.text,
            )
            svg_res = engine.render_storyboard_svg_file(
                output_dir=media_dir,
                filename_stem=f"scene_{node_id}",
                prompt=prompt,
                visual_bible=tree.visual_bible,
                work_title=tree.work_title,
                title=node.title,
                subtitle=f"{node.branch_label or '场景分镜'} · 配置生图模型后可一键渲染真实 CG",
                excerpt=node.summary or node.text[:90],
                focus_characters=[item.name for item in tree.visual_bible.character_anchors[:3]],
            )
            node.media.image_filename = svg_res.filename
            node.media.image_url = self._media_url(run_id, svg_res.filename)
            node.media.image_prompt = svg_res.prompt
            node.media.image_provider = svg_res.provider
            node.media.image_is_placeholder = svg_res.is_placeholder
            node.media.image_status = "ready"
            node.media.updated_at = datetime.now(timezone.utc)
            changed = True
        if changed:
            self._story_tree_store.save(session_dir, tree)
        return tree

    def get_story_tree(self, run_id: str) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        with self._story_tree_lock:
            existing = self._story_tree_store.load(session_dir)
            if existing is not None:
                if run_id == "example-preview-sample_novel" and "node_ch6_grand_truth" not in existing.nodes:
                    existing = None
                elif run_id == "example-preview-honglou_dream" and (
                    "node_hl_ch120" not in existing.nodes
                    or len(existing.visual_bible.character_anchors) < 6
                    or len(existing.fate_flags) < 4
                ):
                    existing = None
                else:
                    if run_id == "example-preview-honglou_dream" and expand_honglou_tree(existing):
                        self._story_tree_store.save(session_dir, existing)
                    return existing

            source_payload = self.get_run_source_text(run_id)
            work_title = (
                (current.work_skill.work_title if current.work_skill else None)
                or Path(current.input_filename or current.session_name).stem
            )
            if run_id == "example-preview-sample_novel":
                example = BUILT_IN_EXAMPLES.get("sample_novel")
                showcase = example.showcase if example else None
                tree = self._story_tree_service.build_sample_interactive_tree(
                    tree_id=run_id,
                    source_filename=current.input_filename,
                    source_text=source_payload.text_content,
                    showcase_excerpt=(
                        (showcase.output_excerpt if showcase else None)
                        or current.latest_output_preview
                        or ""
                    ),
                    evaluation_summary=(
                        (showcase.evaluation_summary if showcase else "")
                        or "原创示范章节，节奏克制。"
                    ),
                    source_run_id=run_id,
                )
                self._story_tree_store.save(session_dir, tree)
                return self._sync_sample_tree_visuals(run_id, session_dir, tree)

            if run_id == "example-preview-honglou_dream":
                tree = build_honglou_complete_tree(
                    tree_id=run_id,
                    source_filename=current.input_filename,
                    source_text=source_payload.text_content,
                    source_run_id=run_id,
                )
                self._story_tree_store.save(session_dir, tree)
                return self._sync_sample_tree_visuals(run_id, session_dir, tree)

            latest_text: str | None = None
            try:
                latest_text = self.get_run_latest_output_text(run_id)
            except ApiError:
                latest_text = current.latest_output_preview or current.latest_candidate_preview

            quality_summary = ""
            if isinstance(current.latest_quality_report, dict):
                quality_summary = str(current.latest_quality_report.get("reason") or "")
            tree = self._story_tree_service.build_initial_tree(
                tree_id=run_id,
                work_title=work_title,
                source_filename=current.input_filename,
                source_text=source_payload.text_content,
                work_skill=current.work_skill,
                arc_options=current.arc_options,
                selected_arc=current.selected_arc,
                latest_chapter_number=current.metrics.latest_chapter_number or current.request.start_chapter,
                latest_chapter_text=latest_text,
                latest_chapter_status=current.status,
                trust_report=current.trust_report,
                quality_summary=quality_summary,
                source_run_id=run_id,
            )
            self._story_tree_store.save(session_dir, tree)
            return self._sync_sample_tree_visuals(run_id, session_dir, tree)

    def activate_story_tree_node(
        self,
        run_id: str,
        request: WebStoryTreeActivateRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        with self._story_tree_lock:
            tree = self._story_tree_store.load(session_dir) or tree
            if request.node_id not in tree.nodes:
                raise ApiError(f"找不到剧情分支节点：{request.node_id}", 404, "Not Found")
            self._story_tree_service.activate_node(tree, request.node_id)
            self._story_tree_store.save(session_dir, tree)
            return tree

    def save_story_tree_visual_bible(
        self,
        run_id: str,
        visual_bible: VisualBible,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        with self._story_tree_lock:
            tree = self._story_tree_store.load(session_dir) or tree
            self._story_tree_service.update_visual_bible(tree, visual_bible)
            self._story_tree_store.save(session_dir, tree)
            return tree

    async def generate_story_tree_choices(
        self,
        run_id: str,
        request: WebStoryTreeChoicesRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        if request.parent_node_id not in tree.nodes:
            raise ApiError(f"找不到剧情节点：{request.parent_node_id}", 404, "Not Found")

        llm_service: LiteLLMService | None = None
        model_name: str | None = None
        try:
            run_settings = self._settings_for_request(current.request, request.runtime_connection)
            has_credentials = bool(
                run_settings.runtime_api_key
                or run_settings.runtime_api_base_url
                or run_settings.deepseek_api_key
                or run_settings.openai_api_key
            )
            if has_credentials:
                llm_service = _lazy("LiteLLMService")(run_settings)
                model_name = run_settings.models.plot_model
        except Exception:
            llm_service = None
            model_name = None

        await self._story_tree_service.generate_next_choices(
            tree=tree,
            parent_node_id=request.parent_node_id,
            flags=set(request.fate_flags),
            work_skill=current.work_skill,
            goal_hint=request.goal_hint.strip(),
            llm_service=llm_service,
            model_name=model_name,
        )
        with self._story_tree_lock:
            self._story_tree_store.save(session_dir, tree)
        return tree

    def branch_story_tree(
        self,
        run_id: str,
        request: WebStoryTreeBranchRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        parent = tree.nodes.get(request.parent_node_id)
        if parent is None:
            raise ApiError(f"找不到父节点：{request.parent_node_id}", 404, "Not Found")

        selected_choices: list[StoryChoiceOption] = []
        choice_map = {item.id: item for item in parent.choices}
        for choice_id in dict.fromkeys(request.choice_ids):
            choice = choice_map.get(choice_id)
            if choice is None:
                raise ApiError(f"当前节点下不存在分岔选项：{choice_id}", 422, "Invalid Input")
            selected_choices.append(choice)

        run_settings = self._settings_for_request(current.request, request.runtime_connection)
        jobs: list[tuple[str, StoryChoiceOption]] = []
        with self._story_tree_lock:
            tree = self._story_tree_store.load(session_dir) or tree
            parent = tree.nodes[request.parent_node_id]
            choice_map = {item.id: item for item in parent.choices}
            for choice_id in dict.fromkeys(request.choice_ids):
                choice = choice_map[choice_id]
                repeat = request.candidate_count if len(request.choice_ids) == 1 else 1
                for _ in range(repeat):
                    pending = self._story_tree_service.create_pending_branch_node(
                        tree=tree,
                        parent_node_id=request.parent_node_id,
                        choice=choice,
                        source_run_id=run_id,
                    )
                    jobs.append((pending.node_id, choice.model_copy(deep=True)))
            if jobs:
                tree.active_node_id = jobs[0][0]
            self._story_tree_store.save(session_dir, tree)

        self._schedule_story_branch_jobs(
            run_id=run_id,
            parent_node_id=request.parent_node_id,
            flags=set(request.fate_flags),
            jobs=jobs,
            user_note=request.user_note.strip(),
            auto_generate_image=request.auto_generate_image,
            run_settings=run_settings,
            media_override=request.media_override,
        )
        return tree

    def _schedule_story_branch_jobs(
        self,
        *,
        run_id: str,
        parent_node_id: str,
        flags: set[str],
        jobs: list[tuple[str, StoryChoiceOption]],
        user_note: str,
        auto_generate_image: bool,
        run_settings: AppSettings,
        media_override: MediaRuntimeOverride | None,
    ) -> None:
        loop = self._ensure_async_runtime()
        key = f"story-branch:{run_id}:{uuid4().hex[:8]}"
        future = asyncio.run_coroutine_threadsafe(
            self._execute_story_branch_jobs_async(
                run_id=run_id,
                parent_node_id=parent_node_id,
                flags=flags,
                jobs=jobs,
                user_note=user_note,
                auto_generate_image=auto_generate_image,
                run_settings=run_settings,
                media_override=media_override,
            ),
            loop,
        )
        with self._runtime_lock:
            self._async_futures[key] = future

        def _cleanup(completed: ConcurrentFuture[None]) -> None:
            with self._runtime_lock:
                self._async_futures.pop(key, None)
            try:
                completed.result()
            except Exception:
                pass

        future.add_done_callback(_cleanup)

    async def _execute_story_branch_jobs_async(
        self,
        *,
        run_id: str,
        parent_node_id: str,
        flags: set[str],
        jobs: list[tuple[str, StoryChoiceOption]],
        user_note: str,
        auto_generate_image: bool,
        run_settings: AppSettings,
        media_override: MediaRuntimeOverride | None,
    ) -> None:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        prefix_text = tree.export_path_text(parent_node_id, flags=flags)
        parent = tree.nodes[parent_node_id].for_flags(flags)
        target_chapter = parent.chapter_number + 1
        branches_dir = session_dir / "branches"
        branches_dir.mkdir(parents=True, exist_ok=True)
        prefix_input = branches_dir / f"{parent_node_id}_prefix.txt"
        prefix_input.write_text(prefix_text, encoding="utf-8")

        for idx, (node_id, choice) in enumerate(jobs):
            try:
                branch_session = f"{current.session_name}-br-{node_id[-8:]}"
                branch_session_dir = self._session_dir(branch_session)
                branch_session_dir.mkdir(parents=True, exist_ok=True)
                director_option = DirectorArcOption(
                    id=choice.id,
                    title=choice.title,
                    character_focus=choice.character_focus,
                    emotional_direction=choice.emotional_direction,
                    must_happen=choice.must_happen,
                    must_not_break=choice.must_not_break,
                    consequences=choice.consequences,
                    risk_flags=choice.risk_flags,
                )
                fallback_options = [
                    director_option,
                    *(
                        DirectorArcOption(
                            id=item.id,
                            title=item.title,
                            character_focus=item.character_focus,
                            emotional_direction=item.emotional_direction,
                            must_happen=item.must_happen,
                            must_not_break=item.must_not_break,
                        )
                        for item in parent.choices
                        if item.id != choice.id
                    ),
                ]
                while len(fallback_options) < 3:
                    pad_idx = len(fallback_options) + 1
                    fallback_options.append(
                        director_option.model_copy(update={"id": f"{choice.id}_pad_{pad_idx}"})
                    )
                arc_bundle = DirectorArcOptions(
                    generated_at=datetime.now(timezone.utc),
                    options=fallback_options[:3],
                )
                (branch_session_dir / "arc_options.json").write_text(
                    arc_bundle.model_dump_json(indent=2),
                    encoding="utf-8",
                )
                constraints = DirectorIntentInternalizer.fallback(
                    raw_intent=user_note or choice.hook_excerpt or choice.title,
                    work_skill=current.work_skill,
                    selected_option=director_option,
                )
                (branch_session_dir / "director_constraints.json").write_text(
                    constraints.model_dump_json(indent=2),
                    encoding="utf-8",
                )
                selected_arc = SelectedArc(
                    selected_option_id=choice.id,
                    selected_at=datetime.now(timezone.utc),
                    arc_options_digest=digest_payload(arc_bundle.model_dump(mode="json")),
                    user_note=user_note,
                    locked_constraints=[
                        *choice.must_happen,
                        *choice.must_not_break,
                        *constraints.internalized_actions,
                    ],
                    director_constraints=constraints,
                )
                (branch_session_dir / "selected_arc.json").write_text(
                    selected_arc.model_dump_json(indent=2),
                    encoding="utf-8",
                )

                orchestrator = _lazy("TaiJianOrchestrator")(run_settings)
                result = await orchestrator.run_revival_generation(
                    input_path=prefix_input,
                    session_name=branch_session,
                    goal_hint=user_note or choice.title,
                    planning_mode=current.request.planning_mode,
                    new_character_budget=current.request.new_character_budget,
                    new_location_budget=current.request.new_location_budget,
                    new_faction_budget=current.request.new_faction_budget,
                    use_existing_index=False,
                    overwrite=True,
                    start_chapter=target_chapter,
                    progress_callback=lambda msg: self._append_log(run_id, f"[分支 {choice.title}] {msg}"),
                )

                chapter_text = ""
                chapter_status = result.status
                quality_summary = ""
                if result.chapters:
                    last_ch = result.chapters[-1]
                    chapter_status = last_ch.status
                    if last_ch.output_path and Path(last_ch.output_path).is_file():
                        chapter_text = Path(last_ch.output_path).read_text(encoding="utf-8")
                    if last_ch.quality_report is not None:
                        quality_summary = last_ch.quality_report.reason or last_ch.quality_report.verdict
                if not chapter_text:
                    candidate = self._read_candidate(branch_session, target_chapter)
                    if candidate:
                        chapter_text = candidate
                if not chapter_text:
                    raise RuntimeError("模型未产出可用章节正文。")

                trust_report = self._load_or_build_trust_report(session_dir=branch_session_dir)

                # Prepare next chapter choices before marking node completed (avoid race & useless unauthenticated LLM calls)
                has_llm_credentials = bool(
                    run_settings.runtime_api_key
                    or run_settings.runtime_api_base_url
                    or run_settings.deepseek_api_key
                    or run_settings.openai_api_key
                )
                llm_service = _lazy("LiteLLMService")(run_settings) if has_llm_credentials else None
                model_name = run_settings.models.plot_model if has_llm_credentials else None

                with self._story_tree_lock:
                    fresh_tree = self._story_tree_store.load(session_dir) or tree
                    temp_node = fresh_tree.nodes[node_id].model_copy(
                        update={"text": chapter_text.strip(), "title": choice.title}
                    )
                    temp_tree = fresh_tree.model_copy(
                        update={"nodes": {**fresh_tree.nodes, node_id: temp_node}}
                    )
                try:
                    next_choices = await self._story_tree_service.generate_next_choices(
                        tree=temp_tree,
                        parent_node_id=node_id,
                        flags=flags,
                        work_skill=current.work_skill,
                        llm_service=llm_service,
                        model_name=model_name,
                    )
                except Exception:
                    next_choices = await self._story_tree_service.generate_next_choices(
                        tree=temp_tree,
                        parent_node_id=node_id,
                        work_skill=current.work_skill,
                    )

                with self._story_tree_lock:
                    fresh_tree = self._story_tree_store.load(session_dir) or tree
                    self._story_tree_service.complete_branch_node(
                        tree=fresh_tree,
                        node_id=node_id,
                        text=chapter_text,
                        title=choice.title,
                        status=chapter_status,
                        trust_status=trust_report.status if trust_report else None,
                        quality_summary=quality_summary,
                        blind_summary=(
                            trust_report.summary if trust_report and trust_report.summary else ""
                        ),
                        next_choices=next_choices,
                        activate=(idx == 0),
                    )
                    if auto_generate_image:
                        fresh_tree.nodes[node_id].media.image_status = "generating"
                    self._story_tree_store.save(session_dir, fresh_tree)

                if auto_generate_image:
                    try:
                        await self.generate_story_node_media(
                            run_id,
                            node_id,
                            WebStoryNodeMediaRequest(kind="image", media_override=media_override),
                        )
                    except Exception:
                        pass
            except Exception as exc:
                with self._story_tree_lock:
                    fresh_tree = self._story_tree_store.load(session_dir) or tree
                    if node_id in fresh_tree.nodes:
                        self._story_tree_service.fail_branch_node(
                            tree=fresh_tree,
                            node_id=node_id,
                            error_message=str(exc),
                        )
                        self._story_tree_store.save(session_dir, fresh_tree)

    @staticmethod
    def _shot_media(
        node: StoryBranchNode, beat_id: str | None, edition_flags: list[str] | None
    ) -> StoryNodeMedia:
        try:
            target = node.edit_target(edition_flags)
        except ValueError as exc:
            raise ApiError(str(exc), 404, "Not Found") from exc
        if not beat_id:
            return target.media
        beat = next((b for b in target.beats if b.beat_id == beat_id), None)
        if not beat:
            raise ApiError(f"找不到镜头节拍：{beat_id}", 404, "Not Found")
        return beat.media

    async def generate_story_node_media(
        self,
        run_id: str,
        node_id: str,
        request: WebStoryNodeMediaRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        media_dir = self._media_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        node = tree.nodes.get(node_id)
        if node is None:
            raise ApiError(f"找不到剧情节点：{node_id}", 404, "Not Found")

        engine = MediaGenerationEngine(self.settings)

        if request.choice_id:
            choice = next((item for item in node.choices if item.id == request.choice_id), None)
            if choice is None:
                raise ApiError(f"找不到分岔选项：{request.choice_id}", 404, "Not Found")
            prompt = VisualPromptComposer.compose_scene_prompt(
                visual_bible=tree.visual_bible,
                work_title=tree.work_title,
                node_title=choice.title,
                scene_text=choice.scene_visual_hint or choice.hook_excerpt,
                focus_characters=choice.character_focus,
                custom_prompt=request.custom_prompt,
            )
            try:
                result = await engine.generate_scene_image(
                    output_dir=media_dir,
                    filename_stem=f"choice_{node_id}_{choice.id}",
                    prompt=prompt,
                    visual_bible=tree.visual_bible,
                    work_title=tree.work_title,
                    title=choice.title,
                    subtitle=choice.tone_tag,
                    excerpt=choice.hook_excerpt,
                    focus_characters=choice.character_focus,
                    override=request.media_override,
                )
            except Exception as exc:
                raise ApiError(str(exc), 422, "Media Generation Failed") from exc
            with self._story_tree_lock:
                fresh = self._story_tree_store.load(session_dir) or tree
                target_node = fresh.nodes[node_id]
                target_choice = next((item for item in target_node.choices if item.id == request.choice_id), None)
                if target_choice is not None:
                    target_choice.preview_image_filename = result.filename
                    target_choice.preview_image_url = self._media_url(run_id, result.filename)
                self._story_tree_store.save(session_dir, fresh)
                return fresh

        source_media = self._shot_media(node, request.beat_id, request.edition_flags)
        node = node.for_flags(set(request.edition_flags))
        if request.kind == "image":
            prompt = VisualPromptComposer.compose_scene_prompt(
                visual_bible=tree.visual_bible,
                work_title=tree.work_title,
                node_title=node.title,
                scene_text=node.summary or node.text[:400],
                focus_characters=[item.name for item in tree.visual_bible.character_anchors[:3]],
                custom_prompt=request.custom_prompt,
            )
            try:
                result = await engine.generate_scene_image(
                    output_dir=media_dir,
                    filename_stem=f"scene_{node_id}_{uuid4().hex[:6]}",
                    prompt=prompt,
                    visual_bible=tree.visual_bible,
                    work_title=tree.work_title,
                    title=node.title,
                    subtitle=node.branch_label or f"第 {node.chapter_number} 章",
                    excerpt=node.summary or node.text[:90],
                    focus_characters=[item.name for item in tree.visual_bible.character_anchors[:3]],
                    override=request.media_override,
                )
            except Exception as exc:
                with self._story_tree_lock:
                    fresh = self._story_tree_store.load(session_dir) or tree
                    media = self._shot_media(fresh.nodes[node_id], request.beat_id, request.edition_flags)
                    media.image_status = "failed"
                    media.image_error = str(exc)
                    self._story_tree_store.save(session_dir, fresh)
                raise ApiError(str(exc), 422, "Image Generation Failed") from exc

            with self._story_tree_lock:
                fresh = self._story_tree_store.load(session_dir) or tree
                media = self._shot_media(fresh.nodes[node_id], request.beat_id, request.edition_flags)
                media.image_filename = result.filename
                media.image_url = self._media_url(run_id, result.filename)
                media.vertical_image_url = None
                media.image_prompt = result.prompt
                media.image_provider = result.provider
                media.image_is_placeholder = result.is_placeholder
                media.image_status = "ready"
                media.image_error = None
                media.source_mode = "placeholder" if result.is_placeholder else "api"
                media.updated_at = datetime.now(timezone.utc)
                self._story_tree_store.save(session_dir, fresh)
                return fresh

        # Video (I2V)
        motion_prompt = VisualPromptComposer.compose_motion_prompt(
            visual_bible=tree.visual_bible,
            node_title=node.title,
            scene_text=node.summary or node.text[:300],
            custom_prompt=request.custom_prompt,
        )
        ref_image_path = (
            media_dir / source_media.image_filename
            if source_media.image_filename and (media_dir / source_media.image_filename).is_file()
            else None
        )
        try:
            result = await engine.generate_motion_video(
                output_dir=media_dir,
                filename_stem=f"motion_{node_id}_{uuid4().hex[:6]}",
                prompt=motion_prompt,
                image_path=ref_image_path,
                override=request.media_override,
            )
        except Exception as exc:
            with self._story_tree_lock:
                fresh = self._story_tree_store.load(session_dir) or tree
                media = self._shot_media(fresh.nodes[node_id], request.beat_id, request.edition_flags)
                media.video_status = "failed"
                media.video_error = str(exc)
                self._story_tree_store.save(session_dir, fresh)
            raise ApiError(str(exc), 422, "Video Generation Failed") from exc

        with self._story_tree_lock:
            fresh = self._story_tree_store.load(session_dir) or tree
            target_media = self._shot_media(fresh.nodes[node_id], request.beat_id, request.edition_flags)
            target_media.video_filename = result.filename
            target_media.video_url = self._media_url(run_id, result.filename)
            target_media.video_prompt = result.prompt
            target_media.video_provider = result.provider
            target_media.video_status = "ready"
            target_media.video_error = None
            target_media.has_audio = result.has_audio
            target_media.source_mode = "api"
            target_media.updated_at = datetime.now(timezone.utc)
            self._story_tree_store.save(session_dir, fresh)
            return fresh

    def get_story_node_storyboard_pack(
        self,
        run_id: str,
        node_id: str,
        custom_prompt: str = "",
        flags: set[str] | None = None,
    ) -> DirectorStoryboardPack:
        tree = self.get_story_tree(run_id)
        node = tree.nodes.get(node_id)
        if node is None:
            raise ApiError(f"找不到剧情节点：{node_id}", 404, "Not Found")
        node = node.for_flags(flags or set())
        return DirectorStoryboardPackBuilder.build(
            work_title=tree.work_title,
            node_id=node.node_id,
            node_title=node.title,
            scene_text=node.summary or node.text[:400],
            visual_bible=tree.visual_bible,
            focus_characters=[item.name for item in tree.visual_bible.character_anchors[:3]],
            reference_image_url=node.media.image_url,
            custom_prompt=custom_prompt,
        )

    def split_story_node_beats(
        self,
        run_id: str,
        node_id: str,
        request: WebStoryNodeBeatsRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        if node_id not in tree.nodes:
            raise ApiError(f"找不到剧情节点：{node_id}", 404, "Not Found")
        with self._story_tree_lock:
            fresh = self._story_tree_store.load(session_dir) or tree
            self._story_tree_service.auto_split_beats(
                tree=fresh,
                node_id=node_id,
                beat_count=request.beat_count,
                edition_flags=request.edition_flags,
            )
            self._story_tree_store.save(session_dir, fresh)
            return fresh

    def upload_story_node_media(
        self,
        *,
        run_id: str,
        node_id: str,
        filename: str,
        content: bytes,
        beat_id: str | None = None,
        edition_flags: list[str] | None = None,
        choice_id: str | None = None,
        character_name: str | None = None,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        media_dir = self._media_dir(current.session_name)
        media_dir.mkdir(parents=True, exist_ok=True)

        ext = Path(filename or "").suffix.lower()
        image_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
        video_exts = {".mp4", ".webm", ".mov"}
        if ext not in image_exts | video_exts:
            raise ApiError("仅支持上传图片（PNG/JPG/WEBP）或视频（MP4/WEBM/MOV）素材。", 422, "Invalid Input")
        if not content:
            raise ApiError("上传的媒体文件为空。", 422, "Invalid Input")
        if len(content) > 80 * 1024 * 1024:
            raise ApiError("单个媒体文件请控制在 80MB 以内。", 413, "Payload Too Large")

        tree = self.get_story_tree(run_id)
        if not character_name and node_id not in tree.nodes:
            raise ApiError(f"找不到剧情节点：{node_id}", 404, "Not Found")
        if not character_name and not choice_id:
            self._shot_media(tree.nodes[node_id], beat_id, edition_flags)

        saved_name = f"upload_{uuid4().hex[:10]}{ext}"
        (media_dir / saved_name).write_bytes(content)
        media_url = self._media_url(run_id, saved_name)
        now = datetime.now(timezone.utc)

        with self._story_tree_lock:
            fresh = self._story_tree_store.load(session_dir) or tree
            if character_name:
                if ext not in image_exts:
                    raise ApiError("角色定妆参考图仅支持图片格式（PNG/JPG/WEBP）。", 422, "Invalid Input")
                anchor = next(
                    (item for item in fresh.visual_bible.character_anchors if item.name == character_name),
                    None,
                )
                if anchor is None:
                    raise ApiError(f"找不到角色视觉锚点：{character_name}", 404, "Not Found")
                anchor.portrait_filename = saved_name
                anchor.portrait_url = media_url
                fresh.visual_bible.updated_at = now
                self._story_tree_store.save(session_dir, fresh)
                return fresh

            node = fresh.nodes[node_id]
            if choice_id:
                if ext not in image_exts:
                    raise ApiError("分岔卡预览图仅支持图片格式。", 422, "Invalid Input")
                choice = next((item for item in node.choices if item.id == choice_id), None)
                if choice is None:
                    raise ApiError(f"找不到分岔选项：{choice_id}", 404, "Not Found")
                choice.preview_image_filename = saved_name
                choice.preview_image_url = media_url
                self._story_tree_store.save(session_dir, fresh)
                return fresh

            target_media = self._shot_media(node, beat_id, edition_flags)

            if ext in image_exts:
                target_media.image_filename = saved_name
                target_media.image_url = media_url
                target_media.vertical_image_url = None
                target_media.image_provider = "manual_upload"
                target_media.image_is_placeholder = False
                target_media.image_status = "ready"
                target_media.image_error = None
                target_media.source_mode = "manual_upload"
                target_media.updated_at = now
            else:
                target_media.video_filename = saved_name
                target_media.video_url = media_url
                target_media.video_provider = "manual_upload"
                target_media.video_status = "ready"
                target_media.video_error = None
                target_media.has_audio = True
                target_media.source_mode = "manual_upload"
                target_media.updated_at = now

            self._story_tree_store.save(session_dir, fresh)
            return fresh

    def branch_story_tree_free_action(
        self,
        run_id: str,
        request: WebStoryTreeFreeActionRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        if request.parent_node_id not in tree.nodes:
            raise ApiError(f"找不到父节点：{request.parent_node_id}", 404, "Not Found")
        with self._story_tree_lock:
            fresh = self._story_tree_store.load(session_dir) or tree
            choice = self._story_tree_service.add_free_action_choice(
                tree=fresh,
                parent_node_id=request.parent_node_id,
                action_text=request.action_text,
                title=request.title,
            )
            self._story_tree_store.save(session_dir, fresh)
        return self.branch_story_tree(
            run_id,
            WebStoryTreeBranchRequest(
                parent_node_id=request.parent_node_id,
                fate_flags=request.fate_flags,
                choice_ids=[choice.id],
                user_note=request.action_text,
                candidate_count=1,
                auto_generate_image=request.auto_generate_image,
                runtime_connection=request.runtime_connection,
                media_override=request.media_override,
            ),
        )

    def update_story_node_text(
        self,
        run_id: str,
        node_id: str,
        request: WebStoryNodeTextUpdateRequest,
    ) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        tree = self.get_story_tree(run_id)
        if node_id not in tree.nodes:
            raise ApiError(f"找不到剧情节点：{node_id}", 404, "Not Found")
        with self._story_tree_lock:
            fresh = self._story_tree_store.load(session_dir) or tree
            self._story_tree_service.update_node_text(
                tree=fresh,
                node_id=node_id,
                new_text=request.text,
                new_title=request.title,
                edition_flags=request.edition_flags,
            )
            self._story_tree_store.save(session_dir, fresh)
            return fresh

    def list_theater_bookshelf(self) -> list[WebTheaterBookshelfItem]:
        items: list[WebTheaterBookshelfItem] = []
        sample_run_id = "example-preview-sample_novel"
        honglou_run_id = "example-preview-honglou_dream"
        builtin_run_map = {
            sample_run_id: "sample_novel",
            honglou_run_id: "honglou_dream",
        }
        with self._lock:
            runs = sorted(self._runs.values(), key=lambda r: r.updated_at, reverse=True)

        has_sample_run = any(run.id == sample_run_id for run in runs)
        if not has_sample_run:
            items.append(
                WebTheaterBookshelfItem(
                    run_id=None,
                    example_id="sample_novel",
                    work_title="雨夜追魂 · 完整互动影游版",
                    subtitle="青石城雨夜悬疑 · 16幕6章长篇分支 · 6重结局 · 免 Key 直接开演",
                    cover_url="/static/theater/scene-yizhuan.jpg",
                    is_builtin_sample=True,
                    status="ready",
                    node_count=8,
                    exploration_percent=100,
                    unlocked_endings=4,
                    active_clues=4,
                )
            )

        has_honglou_run = any(run.id == honglou_run_id for run in runs)
        if not has_honglou_run:
            items.append(
                WebTheaterBookshelfItem(
                    run_id=None,
                    example_id="honglou_dream",
                    work_title="红楼梦·后四十回全本 · 互动影游",
                    subtitle="第 81–120 回全本 · 39 条外篇 · 117 种外篇结局与 24 种全本结局",
                    cover_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                    is_builtin_sample=True,
                    status="ready",
                    node_count=239,
                    exploration_percent=100,
                    unlocked_endings=141,
                    active_clues=8,
                )
            )

        for run in runs:
            session_dir = self._session_dir(run.session_name)
            tree = self._story_tree_store.load(session_dir)
            matched_example_id = builtin_run_map.get(run.id)
            is_builtin = matched_example_id is not None
            if tree is not None:
                if run.id == honglou_run_id and "node_hl_tale_82_turn" not in tree.nodes:
                    tree = self.get_story_tree(run.id)
                stats = tree.exploration_stats()
                active = tree.nodes.get(tree.active_node_id)
                cover = (
                    (active.media.image_url if active and active.media.image_url else None)
                    or (tree.nodes.get("root").media.image_url if tree.nodes.get("root") else None)
                    or "/static/theater/scene-warehouse.jpg"
                )
                items.append(
                    WebTheaterBookshelfItem(
                        run_id=run.id,
                        example_id=matched_example_id,
                        work_title=tree.work_title,
                        subtitle=(
                            f"当前章节：{active.title}"
                            if active
                            else (run.request.goal_hint or run.input_filename)
                        ),
                        cover_url=cover,
                        is_builtin_sample=is_builtin,
                        status=run.status,
                        node_count=stats["node_count"],
                        exploration_percent=stats["exploration_percent"],
                        unlocked_endings=stats["unlocked_endings"],
                        active_clues=stats["active_clues"],
                        updated_at=tree.updated_at,
                    )
                )
            else:
                work_title = (
                    (run.work_skill.work_title if run.work_skill else None)
                    or Path(run.input_filename or run.session_name).stem
                )
                default_cover = (
                    "/static/theater/scene-yizhuan.jpg"
                    if run.id == sample_run_id
                    else "/static/theater/scene-honglou-xiaoxiang.jpg"
                    if run.id == honglou_run_id
                    else "/static/theater/scene-warehouse.jpg"
                )
                items.append(
                    WebTheaterBookshelfItem(
                        run_id=run.id,
                        example_id=matched_example_id,
                        work_title=work_title,
                        subtitle=run.request.goal_hint or f"第 {run.request.start_chapter} 章 · {run.status}",
                        cover_url=default_cover,
                        is_builtin_sample=is_builtin,
                        status=run.status,
                        node_count=239 if run.id == honglou_run_id else 8 if run.id == sample_run_id else 1,
                        exploration_percent=100 if is_builtin else 0,
                        unlocked_endings=141 if run.id == honglou_run_id else 4 if run.id == sample_run_id else 0,
                        active_clues=8 if run.id == honglou_run_id else 4 if run.id == sample_run_id else 0,
                        updated_at=run.updated_at,
                    )
                )
        return items

    def export_story_tree_text(
        self,
        run_id: str,
        node_id: str | None = None,
        fmt: str = "txt",
        flags: set[str] | None = None,
    ) -> WebStoryTreeExport:
        from webapp.models import WebStoryTreeExportChapter

        tree = self.get_story_tree(run_id)
        target = node_id or tree.active_node_id
        if target not in tree.nodes:
            raise ApiError(f"找不到剧情节点：{target}", 404, "Not Found")
        normalized_fmt = "md" if str(fmt).lower() in {"md", "markdown"} else "txt"
        path = tree.path_to(target, flags=flags)
        compiled = tree.compile_manuscript(target, fmt=normalized_fmt, flags=flags)
        chapters = [
            WebStoryTreeExportChapter(
                node_id=node.node_id,
                chapter_number=node.chapter_number,
                title=node.title,
                branch_label=node.branch_label,
                choice_title=node.choice_title or "",
                char_count=len((node.text or "").strip()),
                sibling_count=len(tree.siblings_of(node.node_id)),
            )
            for node in path
        ]
        return WebStoryTreeExport(
            work_title=tree.work_title,
            active_node_id=target,
            chapter_count=len(path),
            text_content=compiled,
            format=normalized_fmt,  # type: ignore[arg-type]
            total_chars=sum(item.char_count for item in chapters),
            chapters=chapters,
        )

    def get_run_media_file(self, run_id: str, filename: str) -> Path:
        current = self.get_run(run_id)
        if not filename or "/" in filename or "\\" in filename or ".." in filename:
            raise ApiError("非法的媒体文件名。", 400, "Bad Request")
        media_dir = self._media_dir(current.session_name).resolve()
        candidate = (media_dir / filename).resolve()
        if media_dir not in candidate.parents or not candidate.is_file():
            raise ApiError("找不到对应的视觉媒体文件。", 404, "Not Found")
        return candidate

    # ── Reader Platform & Creator Publishing ──────────────────────────────────

    def _session_dir_for_published_record(self, record: PublishedWorkRecord) -> Path | None:
        if record.is_builtin or not record.run_id:
            return None
        with self._lock:
            run = self._runs.get(record.run_id)
        if run is None:
            return None
        return self._session_dir(run.session_name)

    def _load_tree_for_published_record(self, record: PublishedWorkRecord) -> StoryTree | None:
        if record.is_builtin or record.work_id in BUILTIN_WORK_IDS:
            return self._reader_catalog.load_builtin_tree(record.work_id)
        session_dir = self._session_dir_for_published_record(record)
        if session_dir is None:
            return None
        existing = self._story_tree_store.load(session_dir)
        if existing is not None:
            return existing
        try:
            return self.get_story_tree(record.run_id)
        except Exception:
            return None

    def _ensure_publishable_story_tree(self, run_id: str) -> StoryTree:
        current = self.get_run(run_id)
        session_dir = self._session_dir(current.session_name)
        existing = self._story_tree_store.load(session_dir)
        if existing is not None and existing.nodes:
            return existing

        try:
            return self.get_story_tree(run_id)
        except ApiError:
            pass

        # Fallback: try assembling an initial tree from latest generated output text
        fallback_text = ""
        try:
            fallback_text = self.get_run_latest_output_text(run_id).strip()
        except ApiError:
            fallback_text = (current.latest_output_preview or current.latest_source_preview or "").strip()

        if not fallback_text:
            raise ValueError(
                "该任务尚未初始化互动剧情树，也没有可导入的原稿或章节文本，请先导入原稿或生成章节后再发布。"
            )

        work_title = (
            (current.work_skill.work_title if current.work_skill else None)
            or Path(current.input_filename or current.session_name).stem
        )
        with self._story_tree_lock:
            tree = self._story_tree_service.build_initial_tree(
                tree_id=run_id,
                work_title=work_title,
                source_filename=current.input_filename,
                source_text=fallback_text,
                work_skill=current.work_skill,
                arc_options=current.arc_options,
                selected_arc=current.selected_arc,
                latest_chapter_number=current.metrics.latest_chapter_number or current.request.start_chapter,
                latest_chapter_text=None,
                latest_chapter_status=current.status,
                trust_report=current.trust_report,
                source_run_id=run_id,
            )
            self._story_tree_store.save(session_dir, tree)
            return self._sync_sample_tree_visuals(run_id, session_dir, tree)

    def get_publish_status(self, run_id: str) -> PublishStatusResponse:
        self.get_run(run_id)
        record = self._reader_catalog.store.get_by_run_id(run_id)
        if record is None:
            return PublishStatusResponse(published=False, work=None)
        tree = self._load_tree_for_published_record(record)
        if tree is None:
            return PublishStatusResponse(published=False, work=None)
        sanitized = sanitize_story_tree_for_reader(record.work_id, tree)
        return PublishStatusResponse(
            published=True,
            work=build_reader_work_summary(record, sanitized),
        )

    def publish_run_to_reader(
        self,
        run_id: str,
        request: PublishWorkRequest,
    ) -> PublishStatusResponse:
        current = self.get_run(run_id)
        tree = self._ensure_publishable_story_tree(run_id)
        existing = self._reader_catalog.store.get_by_run_id(run_id)
        now = datetime.now(timezone.utc)

        default_title = (
            (tree.work_title or "").strip()
            or (current.work_skill.work_title if current.work_skill else "")
            or Path(current.input_filename or current.session_name).stem
        )
        title = (request.title or "").strip() or (existing.title if existing else default_title) or "未命名互动影游"

        if existing is not None and not (request.work_id and request.work_id.strip()):
            work_id = existing.work_id
        else:
            work_id = self._reader_catalog.allocate_work_id(
                request.work_id,
                fallback_title=title,
                run_id=run_id,
            )

        root_node = tree.nodes.get(tree.root_node_id)
        default_synopsis = (root_node.summary if root_node and root_node.summary else "") or (
            current.request.goal_hint or ""
        )
        subtitle = (
            request.subtitle.strip()
            if request.subtitle is not None
            else (existing.subtitle if existing else f"{len(tree.nodes)} 幕互动分支影游")
        )
        author_label = (
            request.author_label.strip()
            if request.author_label is not None and request.author_label.strip()
            else (existing.author_label if existing else "匿名创作者")
        )
        genre = (
            request.genre.strip()
            if request.genre is not None and request.genre.strip()
            else (existing.genre if existing else "互动影游")
        )
        tags = (
            [tag.strip() for tag in request.tags if tag and tag.strip()][:12]
            if request.tags is not None
            else (list(existing.tags) if existing else ["互动影游", "多分支"])
        )
        synopsis = (
            request.synopsis.strip()
            if request.synopsis is not None
            else (existing.synopsis if existing else default_synopsis)
        )
        cover_url = pick_best_cover_url(
            work_id,
            tree,
            request.cover_url if request.cover_url is not None else (existing.cover_url if existing else None),
        )

        record = PublishedWorkRecord(
            work_id=work_id,
            run_id=run_id,
            title=title,
            subtitle=subtitle,
            author_label=author_label,
            genre=genre,
            tags=tags,
            synopsis=synopsis,
            cover_url=cover_url,
            allow_reader_branching=bool(request.allow_reader_branching),
            is_builtin=False,
            published_at=existing.published_at if existing else now,
            updated_at=now,
        )
        self._reader_catalog.store.upsert(record)
        sanitized = sanitize_story_tree_for_reader(record.work_id, tree)
        return PublishStatusResponse(
            published=True,
            work=build_reader_work_summary(record, sanitized),
        )

    def unpublish_run(self, run_id: str) -> PublishStatusResponse:
        self.get_run(run_id)
        self._reader_catalog.store.remove_by_run_id(run_id)
        return PublishStatusResponse(published=False, work=None)

    def list_reader_works(self) -> list[ReaderWorkSummary]:
        return self._reader_catalog.list_reader_works(self._load_tree_for_published_record)

    def get_reader_work(self, work_id: str) -> ReaderWorkDetail:
        record = self._reader_catalog.resolve_record(work_id)
        if record is None:
            raise ApiError(f"找不到已发布的互动作品：{work_id}", 404, "Not Found")
        tree = self._load_tree_for_published_record(record)
        if tree is None:
            raise ApiError(f"作品剧情数据暂不可用：{work_id}", 404, "Not Found")
        return build_reader_work_detail(
            record,
            tree,
            server_llm_configured=self._reader_catalog.is_server_llm_configured(),
        )

    def resolve_reader_media_file(
        self,
        work_id: str,
        filename: str,
        static_dir: Path | None = None,
    ) -> Path:
        try:
            return self._reader_catalog.resolve_media_file(
                work_id=work_id,
                filename=filename,
                static_dir=static_dir or self._static_dir,
                session_dir_for_record=self._session_dir_for_published_record,
            )
        except ValueError as exc:
            raise ApiError(str(exc), 400, "Bad Request") from exc
        except FileNotFoundError as exc:
            raise ApiError(str(exc), 404, "Not Found") from exc

    async def explore_reader_work(
        self,
        work_id: str,
        request: ReaderExploreRequest,
    ) -> ReaderExploreResponse:
        record = self._reader_catalog.resolve_record(work_id)
        if record is None:
            raise ApiError(f"找不到已发布的互动作品：{work_id}", 404, "Not Found")
        tree = self._load_tree_for_published_record(record)
        if tree is None:
            raise ApiError(f"作品剧情数据暂不可用：{work_id}", 404, "Not Found")
        parent = tree.nodes.get(request.node_id)
        if parent is None:
            raise ApiError(f"找不到剧情节点：{request.node_id}", 404, "Not Found")

        # 1. Prebuilt branch: zero latency, zero API key required
        if request.choice_id:
            prebuilt_target_id = self._reader_catalog.find_prebuilt_target_node(
                tree,
                request.node_id,
                request.choice_id,
            )
            if prebuilt_target_id is not None:
                detail = build_reader_work_detail(
                    record,
                    tree,
                    server_llm_configured=self._reader_catalog.is_server_llm_configured(),
                    active_node_id=prebuilt_target_id,
                )
                return ReaderExploreResponse(
                    work=detail,
                    new_node_id=prebuilt_target_id,
                    generated_by="prebuilt",
                )

        # 2. Live AI branch exploration requires permission on the published work
        if not record.allow_reader_branching:
            raise ApiError(
                "该作品已关闭阅读者自由分支探索，仅支持游玩创作者已发布的剧情路线。",
                403,
                "Forbidden",
            )

        cleaned_action = (request.action_text or "").strip()
        if not request.choice_id and not cleaned_action:
            raise ApiError("请选择一个剧情分支，或输入你的自由行动描述。", 422, "Invalid Input")

        override = request.runtime_api_override
        if override is not None:
            base_url = (override.api_base_url or "").strip()
            if base_url and not base_url.startswith(("http://", "https://")):
                raise ApiError("API endpoint 必须以 http:// 或 https:// 开头。", 422, "Invalid Input")

        has_byo = bool(
            override is not None
            and ((override.api_key or "").strip() or (override.api_base_url or "").strip())
        )
        has_server = self._reader_catalog.is_server_llm_configured()
        if not has_byo and not has_server:
            raise ApiError(
                "当前服务器未配置默认推理模型。请在阅读器中填写你自己的临时 API Endpoint / Key（绝不落盘），即可实时生成新支线。",
                422,
                "Model Credentials Required",
            )

        # Build ephemeral settings (BYO override is kept strictly in memory and never persisted)
        run_settings = self._settings_for_request(WebRunRequest(), override)
        generated_by = "byo_llm" if has_byo else "server_llm"

        working_tree = tree.model_copy(deep=True)
        working_parent = working_tree.nodes[request.node_id]
        chosen_option: StoryChoiceOption | None = None
        if request.choice_id:
            chosen_option = next(
                (item for item in working_parent.choices if item.id == request.choice_id),
                None,
            )
            if chosen_option is None:
                raise ApiError(f"当前节点下不存在分岔选项：{request.choice_id}", 422, "Invalid Input")
        else:
            chosen_option = self._story_tree_service.add_free_action_choice(
                tree=working_tree,
                parent_node_id=request.node_id,
                action_text=cleaned_action,
            )

        try:
            new_node = await self._reader_catalog.generate_reader_branch_node(
                tree=working_tree,
                parent_node_id=request.node_id,
                flags=set(request.fate_flags),
                choice=chosen_option,
                action_text=cleaned_action or None,
                tone=request.tone,
                run_settings=run_settings,
                source_run_id="" if record.is_builtin else record.run_id,
            )
        except Exception as exc:
            raise ApiError(f"探索新分支生成失败：{exc}", 502, "Generation Failed") from exc

        # Persist safely: builtin goes to reader_sessions/<work_id>_tree.json; creator works to session story_tree.json
        if record.is_builtin:
            self._reader_catalog.save_builtin_tree(working_tree, record.work_id)
            persisted_tree = working_tree
        else:
            session_dir = self._session_dir_for_published_record(record)
            if session_dir is not None:
                with self._story_tree_lock:
                    self._story_tree_store.save(session_dir, working_tree)
            persisted_tree = working_tree
            if request.generate_media and record.run_id:
                try:
                    persisted_tree = await self.generate_story_node_media(
                        record.run_id,
                        new_node.node_id,
                        WebStoryNodeMediaRequest(kind="image"),
                    )
                except Exception:
                    pass

        detail = build_reader_work_detail(
            record,
            persisted_tree,
            server_llm_configured=has_server,
            active_node_id=new_node.node_id,
        )
        return ReaderExploreResponse(
            work=detail,
            new_node_id=new_node.node_id,
            generated_by=generated_by,  # type: ignore[arg-type]
        )

    def export_reader_work_html(
        self,
        work_id: str,
        static_dir: Path | None = None,
    ) -> tuple[ReaderWorkDetail, str]:
        detail = self.get_reader_work(work_id)
        target_static = static_dir or self._static_dir

        def _resolver(filename: str) -> Path | None:
            try:
                return self.resolve_reader_media_file(work_id, filename, static_dir=target_static)
            except ApiError:
                return None

        html_content = export_playable_theater_html(
            work=detail,
            static_dir=target_static,
            media_resolver=_resolver,
        )
        return detail, html_content


class _ReferenceProfileBundle(BaseModel):
    profiles: list[ReferenceProfile] = Field(default_factory=list)
