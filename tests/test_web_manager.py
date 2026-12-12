from __future__ import annotations

import asyncio
import threading
from datetime import datetime, timezone
from pathlib import Path

from config.settings import AppSettings
from core.benchmarking.multi_chapter import (
    ChapterBaselineMetrics,
    ChapterBaselineScore,
    ChapterRevivalGateSummary,
    MultiChapterBenchmarkReport,
)
from core.benchmarking.runner import BenchmarkReport, CandidateReport, CandidateScore, PairwiseJudgement
from core.llm.litellm_client import LLMUsageSummary
from core.models.arc_outline import ArcOutline
from core.models.chapter_brief import ChapterBrief
from core.models.evaluation import ChapterEvaluation, EvaluationScore
from core.models.lorebook import LorebookBundle
from core.models.reference_profile import ReferenceProfile
from core.models.revival import (
    BlindChallenge,
    BlindChallengeExcerpt,
    DirectorArcOption,
    DirectorArcOptions,
    DirectorIntentTranslation,
    RevivalTrustCheck,
    RevivalTrustReport,
    SelectedArc,
    WorkSkill,
)
from core.models.story_state import StoryWorldState
from core.models.style_profile import ExtractionSnapshot, StyleProfile
from core.models.world_model import WorldModel
from orchestrator import ChapterRunResult, PipelineRunResult, RevivalAnalysisResult
from pipeline.revival import digest_payload
from pipeline.stage1_extraction.novel_indexer import IndexingResult
from webapp.manager import WebRunManager
from webapp.models import (
    WebDirectorPlan,
    WebDirectorPlanChapterItem,
    WebDirectorPlanUpdate,
    WebArcSelectionRequest,
    WebBlindChallengeRatingRequest,
    WebRunDetail,
    WebRunProgress,
    WebRunRequest,
    WebRuntimeConnectionTestRequest,
    WebRuntimeApiOverride,
    WebTrustRevisionNotesUpdate,
)


def build_settings(tmp_path: Path) -> AppSettings:
    settings = AppSettings(
        work_dir=tmp_path,
        input_dir=tmp_path / "input",
        output_dir=tmp_path / "output",
        sessions_dir=tmp_path / "sessions",
        lightrag_dir=tmp_path / "lightrag",
        benchmarks_dir=tmp_path / "benchmarks",
        web_dir=tmp_path / "web",
        web_uploads_dir=tmp_path / "web" / "uploads",
        web_runs_dir=tmp_path / "web" / "runs",
    )
    settings.ensure_directories()
    return settings


def test_web_run_manager_loads_persisted_runs(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    now = datetime.now(timezone.utc)
    run = WebRunDetail(
        id="persisted-run",
        status="completed",
        created_at=now,
        updated_at=now,
        session_name="persisted-session",
        input_filename="novel.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=5, completed_steps=5, message="运行完成"),
        input_path="novel.txt",
        log_messages=["任务已创建", "运行完成"],
    )
    run_path = settings.web_runs_dir / "persisted-run.json"
    run_path.write_text(run.model_dump_json(indent=2), encoding="utf-8")

    manager = WebRunManager(settings)
    runs = manager.list_runs()

    assert len(runs) == 1
    assert runs[0].id == "persisted-run"
    assert manager.get_run("persisted-run").session_name == "persisted-session"


def test_web_run_manager_decodes_gbk_upload(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)

    input_path, suggested_name = manager.save_uploaded_text(
        "旧城夜雨.txt",
        "第一章 雨夜追魂".encode("gbk"),
    )

    assert suggested_name == "novel"
    assert input_path.exists()
    assert "第一章 雨夜追魂" in input_path.read_text(encoding="utf-8")


def test_web_run_manager_loads_workspace_artifacts(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "demo-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    input_path = settings.web_uploads_dir / "demo.txt"
    input_path.write_text(
        "第一章 测试\n\n沈照站在义庄门口。\n\n雨越下越大。\n\n一队人已经到了门外。",
        encoding="utf-8",
    )

    (session_dir / "run_manifest.json").write_text(
        WebRunDetail(
            id="run-1",
            status="completed",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            session_name="demo-session",
            input_filename="demo.txt",
            request=WebRunRequest(chapters=1, start_chapter=1),
            progress=WebRunProgress(total_steps=5, completed_steps=5),
            input_path=str(input_path),
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "stage1_snapshot.json").write_text(
        '{"style_profile":{"summary":"沉稳"},"story_state":{"summary":"旧案重启"}}',
        encoding="utf-8",
    )
    (session_dir / "world_model.json").write_text(
        WorldModel(summary="世界扩张").model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "lorebook.json").write_text(
        LorebookBundle().model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "selected_references.json").write_text(
        '{"profiles":[{"name":"世界扩张参考","reference_type":"world"}]}',
        encoding="utf-8",
    )
    (session_dir / "chapter_1_brief.json").write_text(
        ChapterBrief(chapter_number=1, chapter_goal="拿到线索").model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "chapter_1_evaluation.json").write_text(
        ChapterEvaluation(chapter_number=1, summary="推进稳定").model_dump_json(indent=2),
        encoding="utf-8",
    )
    candidates_dir = session_dir / "candidates"
    candidates_dir.mkdir(exist_ok=True)
    (candidates_dir / "chapter_1_skeleton_candidate_1.json").write_text("{}", encoding="utf-8")
    (candidates_dir / "chapter_1_draft_candidate_1.md").write_text("候选正文", encoding="utf-8")
    arcs_dir = session_dir / "arcs"
    arcs_dir.mkdir(exist_ok=True)
    (arcs_dir / "arc_0001_0003.json").write_text(
        ArcOutline(
            arc_id="arc_0001_0003",
            arc_theme="旧案发酵",
            arc_goal="把冲突推到台前",
            chapters_span=[1, 3],
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )

    result = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        session_name="demo-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=5, completed_steps=5),
        input_path=str(input_path),
        stage1_snapshot_path=str(session_dir / "stage1_snapshot.json"),
    )
    manager._runs["run-1"] = result
    manager._populate_outputs(
        "run-1",
        type(
            "PipelineResult",
            (),
            {
                "session_name": "demo-session",
                "status": "completed_with_warnings",
                "stage1_snapshot_path": str(session_dir / "stage1_snapshot.json"),
                "chapters": [
                    type(
                        "ChapterResult",
                        (),
                        {
                            "chapter_number": 1,
                            "status": "completed",
                            "chapter_goal": "拿到线索",
                            "output_path": None,
                            "quality_report": None,
                            "consistency_report": None,
                            "elapsed_seconds": 1.2,
                            "skeleton_path": str(session_dir / "chapter_1_skeleton.json"),
                            "draft_path": str(session_dir / "chapter_1_draft.md"),
                        },
                    )()
                ],
                "total_usage": type(
                    "Usage",
                    (),
                    {
                        "calls": 0,
                        "total_tokens": 0,
                        "total_cost_usd": 0.0,
                    },
                )(),
            },
        )(),
    )

    detail = manager.get_run("run-1")

    assert detail.status == "completed_with_warnings"
    assert detail.world_model["summary"] == "世界扩张"
    assert detail.selected_references[0]["name"] == "世界扩张参考"
    assert detail.arc_outlines[0]["arc_id"] == "arc_0001_0003"
    assert detail.latest_chapter_brief["chapter_goal"] == "拿到线索"
    assert detail.latest_chapter_evaluation["summary"] == "推进稳定"
    assert detail.latest_skeleton_candidate_paths[0].endswith("chapter_1_skeleton_candidate_1.json")
    assert detail.latest_draft_candidate_paths[0].endswith("chapter_1_draft_candidate_1.md")
    assert detail.latest_source_preview_label == "原文断点"
    assert "一队人已经到了门外" in (detail.latest_source_preview or "")


def test_web_run_manager_saves_and_loads_director_plan(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    now = datetime.now(timezone.utc)
    session_dir = settings.sessions_dir / "demo-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=now,
        updated_at=now,
        session_name="demo-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=2, start_chapter=3),
        progress=WebRunProgress(total_steps=5, completed_steps=5),
        input_path=str(settings.web_uploads_dir / "demo.txt"),
    )

    saved = manager.save_director_plan(
        "run-1",
        WebDirectorPlanUpdate(
            summary="把三章推进拆成稳住、加压、收束。",
            chapter_window_start=3,
            chapter_window_end=4,
            notes="先保人物声口，再保节奏。",
            chapter_queue=[
                WebDirectorPlanChapterItem(
                    chapter_number=3,
                    title="起势",
                    goal="让冲突显形",
                    status="writing",
                    notes="先写主角反应。",
                ),
                WebDirectorPlanChapterItem(
                    chapter_number=4,
                    title="加压",
                    goal="把旧线索重新压回台面",
                    status="planned",
                    notes="留一个可回收的钩子。",
                ),
            ],
        ),
    )

    loaded = manager.get_director_plan("run-1")
    detail = manager.get_run("run-1")

    assert saved.session_name == "demo-session"
    assert saved.summary == "把三章推进拆成稳住、加压、收束。"
    assert loaded.chapter_queue[0].title == "起势"
    assert loaded.chapter_queue[1].status == "planned"
    assert (session_dir / "director_plan.json").exists()
    assert detail.artifact_paths.director_plan is not None
    assert detail.artifact_paths.director_plan.endswith("director_plan.json")


def test_web_run_manager_tests_runtime_connection(tmp_path: Path, monkeypatch) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    captured: dict[str, object] = {}

    class FakeLiteLLMService:
        def __init__(self, service_settings):
            captured["settings"] = service_settings

        async def complete_text(self, **kwargs):
            captured["kwargs"] = kwargs
            return type("Response", (), {"text": "连接成功"})()

    monkeypatch.setattr("webapp.manager.LiteLLMService", FakeLiteLLMService)

    result = asyncio.run(
        manager.test_runtime_connection(
            WebRuntimeConnectionTestRequest(
                api_base_url="https://openrouter.ai/api/v1",
                api_key="sk-demo",
                wire_api="responses",
                model="openai/gpt-4.1-mini",
            )
        )
    )

    assert result.ok is True
    assert result.model == "openai/gpt-4.1-mini"
    assert result.wire_api == "responses"
    assert result.response_preview == "连接成功"
    assert captured["settings"].runtime_api_base_url == "https://openrouter.ai/api/v1"
    assert captured["settings"].runtime_api_key == "sk-demo"
    assert captured["settings"].runtime_wire_api == "responses"
    assert captured["kwargs"]["model"] == "openai/gpt-4.1-mini"
    assert captured["kwargs"]["temperature"] == 0.0
    assert captured["kwargs"]["max_tokens"] == 16
    assert captured["kwargs"]["operation"] == "runtime_connection_test"


def test_web_run_manager_populates_revival_analysis_artifacts(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    input_path = settings.web_uploads_dir / "demo.txt"
    input_path.write_text("第一章 测试\n\n沈照站在义庄门口。", encoding="utf-8")
    now = datetime.now(timezone.utc)

    snapshot = ExtractionSnapshot(
        style_profile=StyleProfile(summary="沉稳"),
        story_state=StoryWorldState(summary="旧案重启"),
    )
    (session_dir / "stage1_snapshot.json").write_text(snapshot.model_dump_json(indent=2), encoding="utf-8")
    (session_dir / "world_model.json").write_text(WorldModel(summary="世界扩张").model_dump_json(indent=2), encoding="utf-8")
    (session_dir / "lorebook.json").write_text(LorebookBundle().model_dump_json(indent=2), encoding="utf-8")
    (session_dir / "selected_references.json").write_text('{"profiles":[]}', encoding="utf-8")
    (session_dir / "revival_workspace.json").write_text(
        '{"schema_version":"1.0","source_digest":"abc123","chapters":[],"style_bible":{"generated_at":"2026-01-01T00:00:00Z"},"forbidden_words":[]}',
        encoding="utf-8",
    )
    (session_dir / "work_skill.json").write_text(
        WorkSkill(source_digest="abc123", generated_at=now, voice_rules=["沉稳"]).model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "arc_options.json").write_text(
        DirectorArcOptions(
            generated_at=now,
            options=[
                DirectorArcOption(id="arc_a", title="稳住节奏"),
                DirectorArcOption(id="arc_b", title="情绪升温"),
                DirectorArcOption(id="arc_c", title="局势逼转"),
            ],
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "director_constraints.json").write_text(
        DirectorIntentTranslation(
            raw_intent="推进关系变化",
            internalized_actions=["旧物触发言语有异"],
            scene_constraints=["不可直写解释"],
            forbidden_leaks=["关系变化"],
            status="generated",
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "trust_report.json").write_text(
        RevivalTrustReport(
            status="not_ready",
            summary="尚未生成章节。",
            generated_at=now,
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    run = WebRunDetail(
        id="run-1",
        status="analyzing",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=1),
        input_path=str(input_path),
    )
    manager._runs["run-1"] = run

    manager._populate_revival_analysis_outputs(
        "run-1",
        RevivalAnalysisResult(
            session_name="revival-session",
            input_path=str(input_path),
            stage1_snapshot_path=str(session_dir / "stage1_snapshot.json"),
            world_model_path=str(session_dir / "world_model.json"),
            work_skill_path=str(session_dir / "work_skill.json"),
            arc_options_path=str(session_dir / "arc_options.json"),
            index_result=IndexingResult(source_path=str(input_path), chunk_count=1, character_count=20),
        ),
    )

    detail = manager.get_run("run-1")
    assert detail.status == "awaiting_arc_selection"
    assert detail.work_skill is not None
    assert detail.work_skill.voice_rules == ["沉稳"]
    assert detail.arc_options is not None
    assert detail.arc_options_digest == digest_payload(detail.arc_options.model_dump(mode="json"))
    assert len(detail.arc_options.options) == 3
    assert detail.director_constraints is not None
    assert detail.director_constraints.status == "generated"
    assert detail.trust_report is not None
    assert detail.trust_report.status == "not_ready"
    assert detail.artifact_paths.work_skill and detail.artifact_paths.work_skill.endswith("work_skill.json")
    assert detail.artifact_paths.arc_options and detail.artifact_paths.arc_options.endswith("arc_options.json")
    assert detail.artifact_paths.director_constraints and detail.artifact_paths.director_constraints.endswith("director_constraints.json")
    assert detail.artifact_paths.trust_report and detail.artifact_paths.trust_report.endswith("trust_report.json")
    assert detail.artifact_paths.revival_workspace and detail.artifact_paths.revival_workspace.endswith("revival_workspace.json")


def test_web_run_manager_selects_revival_arc(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    (session_dir / "arc_options.json").write_text(
        DirectorArcOptions(
            generated_at=now,
            options=[
                DirectorArcOption(id="arc_a", title="稳住节奏", must_happen=["推进黑玉"]),
                DirectorArcOption(id="arc_b", title="情绪升温"),
                DirectorArcOption(id="arc_c", title="局势逼转"),
            ],
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="awaiting_arc_selection",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
    )
    scheduled: list[str] = []
    manager._schedule_revival_generation = lambda run_id, run_settings=None: scheduled.append(run_id)  # type: ignore[method-assign]

    summary = manager.select_revival_arc(
        "run-1",
        WebArcSelectionRequest(
            selected_option_id="arc_a",
            user_note="稳住声口",
            director_constraints=DirectorIntentTranslation(
                raw_intent="推进关系变化",
                internalized_actions=["让旧物引出旁人传话"],
                scene_constraints=["不可直写解释"],
                forbidden_leaks=["关系变化"],
                status="generated",
            ),
        ),
    )

    assert summary.status == "generating"
    assert scheduled == ["run-1"]
    detail = manager.get_run("run-1")
    assert detail.selected_arc is not None
    assert detail.selected_arc.selected_option_id == "arc_a"
    assert detail.selected_arc.director_constraints is not None
    assert "让旧物引出旁人传话" in detail.selected_arc.locked_constraints
    assert detail.director_constraints is not None
    assert detail.director_constraints.status == "user_edited"
    assert (session_dir / "selected_arc.json").exists()
    assert (session_dir / "director_constraints.json").exists()

    duplicate_summary = manager.select_revival_arc(
        "run-1",
        WebArcSelectionRequest(selected_option_id="arc_a"),
    )

    assert duplicate_summary.status == "generating"
    assert scheduled == ["run-1"]


def test_web_run_manager_rejects_invalid_revival_arc(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    (session_dir / "arc_options.json").write_text(
        DirectorArcOptions(
            generated_at=now,
            options=[
                DirectorArcOption(id="arc_a", title="稳住节奏"),
                DirectorArcOption(id="arc_b", title="情绪升温"),
                DirectorArcOption(id="arc_c", title="局势逼转"),
            ],
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="awaiting_arc_selection",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
    )

    try:
        manager.select_revival_arc(
            "run-1",
            WebArcSelectionRequest(selected_option_id="missing"),
        )
    except Exception as exc:
        assert "找不到对应的人物走向" in str(exc)
    else:
        raise AssertionError("invalid arc should fail")


def test_web_run_manager_rejects_stale_revival_arc_digest(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    (session_dir / "arc_options.json").write_text(
        DirectorArcOptions(
            generated_at=now,
            options=[
                DirectorArcOption(id="arc_a", title="稳住节奏"),
                DirectorArcOption(id="arc_b", title="情绪升温"),
                DirectorArcOption(id="arc_c", title="局势逼转"),
            ],
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="awaiting_arc_selection",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
    )

    try:
        manager.select_revival_arc(
            "run-1",
            WebArcSelectionRequest(selected_option_id="arc_a", arc_options_digest="stale"),
        )
    except Exception as exc:
        assert "人物走向选项已过期" in str(exc)
    else:
        raise AssertionError("stale arc digest should fail")


def test_web_run_manager_gets_and_saves_director_constraints(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    now = datetime.now(timezone.utc)
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="awaiting_arc_selection",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1, goal_hint="推进人物弧光"),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
        work_skill=WorkSkill(source_digest="abc123", generated_at=now, voice_rules=["话少"]),
    )

    fallback = manager.get_director_constraints("run-1")
    saved = manager.save_director_constraints(
        "run-1",
        fallback.model_copy(
            update={
                "internalized_actions": ["旧物触发言语有异"],
                "scene_constraints": ["不可直写解释"],
            }
        ),
    )

    assert fallback.status == "fallback"
    assert saved.status == "user_edited"
    assert (settings.sessions_dir / "revival-session" / "director_constraints.json").exists()
    detail = manager.get_run("run-1")
    assert detail.director_constraints is not None
    assert detail.director_constraints.internalized_actions == ["旧物触发言语有异"]


def test_web_run_manager_saves_blind_challenge_rating(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    (session_dir / "blind_challenge.json").write_text(
        BlindChallenge(
            excerpt_text="沈照站在雨里。",
            excerpt_char_count=7,
            excerpts=[
                BlindChallengeExcerpt(
                    excerpt_id="A",
                    text="沈照站在雨里。",
                    excerpt_char_count=7,
                    source_note="generated",
                ),
                BlindChallengeExcerpt(
                    excerpt_id="B",
                    text="原文片段。",
                    excerpt_char_count=4,
                    source_note="chapter_1",
                ),
            ],
            generated_excerpt_id="A",
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
    )

    detail = manager.save_blind_challenge_rating(
        "run-1",
        WebBlindChallengeRatingRequest(
            voice_match_score=5,
            rhythm_match_score=4,
            character_voice_score=5,
            notes="像原书",
        ),
    )

    assert detail.blind_challenge is not None
    assert detail.blind_challenge.ratings is not None
    assert detail.blind_challenge.ratings.voice_match_score == 5
    assert detail.blind_challenge.excerpts[0].excerpt_id == "A"
    payload = detail.blind_challenge.model_dump(mode="json")
    assert "generated_excerpt_id" not in payload
    assert "excerpt_text" not in payload
    assert all("source_note" not in item for item in payload["excerpts"])
    assert "blind_challenge.json" in (detail.artifact_paths.blind_challenge or "")
    assert detail.trust_report is not None
    assert "trust_report.json" in (detail.artifact_paths.trust_report or "")


def test_web_run_manager_preserves_revision_notes_when_saving_blind_rating(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    existing_report = RevivalTrustReport(
        status="warning",
        summary="需要修订。",
        generated_at=now,
        revision_notes=["用户手写：保留这条修订提示。"],
    )
    (session_dir / "blind_challenge.json").write_text(
        BlindChallenge(
            excerpt_text="沈照站在雨里。",
            excerpt_char_count=7,
            excerpts=[
                BlindChallengeExcerpt(
                    excerpt_id="A",
                    text="沈照站在雨里。",
                    excerpt_char_count=7,
                    source_note="generated",
                )
            ],
            generated_excerpt_id="A",
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
        trust_report=existing_report,
    )

    detail = manager.save_blind_challenge_rating(
        "run-1",
        WebBlindChallengeRatingRequest(
            voice_match_score=2,
            rhythm_match_score=4,
            character_voice_score=5,
            notes="声口不像",
        ),
    )

    assert detail.trust_report is not None
    assert detail.trust_report.revision_notes[0] == "用户手写：保留这条修订提示。"
    assert any("人工盲测评分" in note for note in detail.trust_report.revision_notes)
    stored = RevivalTrustReport.model_validate_json(
        (session_dir / "trust_report.json").read_text(encoding="utf-8")
    )
    assert stored.revision_notes == detail.trust_report.revision_notes


def test_web_run_manager_saves_trust_revision_notes(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    now = datetime.now(timezone.utc)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    report = RevivalTrustReport(
        status="warning",
        summary="需要修订。",
        generated_at=now,
        checks=[
            RevivalTrustCheck(
                id="quality_report",
                label="章节质量",
                status="warning",
                recommended_action="补足章节长度。",
            )
        ],
        recommended_actions=["补足章节长度。"],
        revision_notes=["旧提示"],
    )
    (session_dir / "trust_report.json").write_text(
        report.model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="completed_with_warnings",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
        trust_report=report,
    )

    detail = manager.save_trust_revision_notes(
        "run-1",
        WebTrustRevisionNotesUpdate(
            revision_notes=["  补足章节长度。  ", "", "补足章节长度。", "增加短句对白。"],
        ),
    )

    assert detail.trust_report is not None
    assert detail.trust_report.revision_notes == ["补足章节长度。", "增加短句对白。"]
    assert "trust_report.json" in (detail.artifact_paths.trust_report or "")
    stored = RevivalTrustReport.model_validate_json(
        (session_dir / "trust_report.json").read_text(encoding="utf-8")
    )
    assert stored.revision_notes == ["补足章节长度。", "增加短句对白。"]


def test_web_run_manager_hydrates_previous_trust_report(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    now = datetime.now(timezone.utc)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    previous_report = RevivalTrustReport(
        status="fail",
        summary="上一版失败。",
        generated_at=now,
        checks=[
            RevivalTrustCheck(
                id="clean_prose",
                label="clean prose",
                status="fail",
                recommended_action="去掉现代词。",
            )
        ],
    )
    (session_dir / "previous_trust_report.json").write_text(
        previous_report.model_dump_json(indent=2),
        encoding="utf-8",
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
    )

    detail = manager.get_run("run-1")

    assert detail.previous_trust_report is not None
    assert detail.previous_trust_report.status == "fail"
    assert detail.previous_trust_report.checks[0].id == "clean_prose"
    assert "previous_trust_report.json" in (detail.artifact_paths.previous_trust_report or "")


def test_web_run_manager_failure_trust_report_preserves_revision_notes(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    now = datetime.now(timezone.utc)
    run = WebRunDetail(
        id="run-1",
        status="generating",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=2),
        input_path="demo.txt",
        trust_report=RevivalTrustReport(
            status="warning",
            summary="需要修订。",
            generated_at=now,
            revision_notes=["用户手写：先扩写场景。"],
        ),
    )

    report, report_path = manager._write_failure_trust_report(  # noqa: SLF001
        run=run,
        message="模型接口超时",
    )

    assert report_path.name == "trust_report.json"
    assert report.revision_notes[0] == "用户手写：先扩写场景。"
    assert any("不要沿用失败产物" in note for note in report.revision_notes)
    stored = RevivalTrustReport.model_validate_json(report_path.read_text(encoding="utf-8"))
    assert stored.revision_notes == report.revision_notes


def test_web_run_manager_restarts_generation_from_revision_notes(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    now = datetime.now(timezone.utc)
    session_dir = settings.sessions_dir / "revival-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    selected_arc = SelectedArc(
        selected_option_id="arc_a",
        selected_at=now,
        arc_options_digest="digest",
        user_note="稳住声口",
    )
    report = RevivalTrustReport(
        status="warning",
        summary="需要修订。",
        generated_at=now,
        revision_notes=["旧提示"],
    )
    manager._runs["run-1"] = WebRunDetail(
        id="run-1",
        status="completed_with_warnings",
        created_at=now,
        updated_at=now,
        session_name="revival-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=4, completed_steps=4),
        input_path="demo.txt",
        selected_arc=selected_arc,
        trust_report=report,
    )
    scheduled = []
    manager._schedule_revival_generation = lambda run_id, settings, notes: scheduled.append((run_id, notes))

    summary = manager.restart_revival_generation_from_revision_notes(
        "run-1",
        WebTrustRevisionNotesUpdate(revision_notes=["补足章节长度。", "增加短句对白。"]),
    )

    assert summary.status == "generating"
    assert scheduled == [("run-1", ["补足章节长度。", "增加短句对白。"])]
    detail = manager.get_run("run-1")
    assert detail.trust_report is not None
    assert detail.trust_report.revision_notes == ["补足章节长度。", "增加短句对白。"]
    assert detail.previous_trust_report is not None
    assert detail.previous_trust_report.status == "warning"
    assert detail.previous_trust_report.revision_notes == ["补足章节长度。", "增加短句对白。"]
    assert detail.progress.message == "已保存修订提示，开始重新生成"
    assert (session_dir / "selected_arc.json").exists()
    assert (session_dir / "trust_report.json").exists()
    assert (session_dir / "previous_trust_report.json").exists()
    assert "previous_trust_report.json" in (detail.artifact_paths.previous_trust_report or "")


def test_web_run_manager_lists_benchmarks(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    report_dir = settings.benchmarks_dir / "demo" / "cases" / "1_to_2" / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    report = BenchmarkReport(
        dataset_name="demo",
        case_name="1_to_2",
        prefix_chapter_count=1,
        target_chapter_number=2,
        source_path="source.txt",
        prefix_path="prefix.txt",
        reference_path="reference.txt",
        system_session_name="demo-session",
        system_manifest_path="manifest.json",
        system_output_path="system.md",
        baseline_output_path="baseline.md",
        pairwise=PairwiseJudgement(winner="system", confidence=0.9, reasoning=["更稳", "更像原著"]),
        system_report=CandidateReport(
            label="system",
            output_path="system.md",
            score=CandidateScore(
                plot_alignment=0.9,
                character_consistency=0.9,
                style_similarity=0.8,
                readability=0.8,
                overall=0.85,
                strengths=["剧情推进稳"],
                weaknesses=["爆点稍弱"],
                summary="更稳",
            ),
            elapsed_seconds=12.3,
        ),
        baseline_report=CandidateReport(
            label="baseline",
            output_path="baseline.md",
            score=CandidateScore(
                plot_alignment=0.6,
                character_consistency=0.6,
                style_similarity=0.6,
                readability=0.6,
                overall=0.6,
                strengths=["语言顺"],
                weaknesses=["偏离原著"],
                summary="一般",
            ),
            elapsed_seconds=8.4,
        ),
        total_usage=LLMUsageSummary(total_tokens=1234, total_cost_usd=0.12),
        report_markdown_path=str(report_dir / "benchmark_report.md"),
        report_json_path=str(report_dir / "benchmark_report.json"),
    )
    (report_dir / "benchmark_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")

    summaries = manager.list_benchmarks()
    detail = manager.get_benchmark("demo", "1_to_2")

    assert summaries[0].dataset_name == "demo"
    assert summaries[0].winner == "system"
    assert detail.system_score == 0.85
    assert detail.system_strengths == ["剧情推进稳"]
    assert detail.baseline_weaknesses == ["偏离原著"]
    assert detail.pairwise_reasoning == ["更稳", "更像原著"]


def test_web_run_manager_reads_multi_chapter_benchmark_detail(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    report_dir = settings.benchmarks_dir / "demo" / "cases" / "2_to_3_1ch" / "multi_report"
    report_dir.mkdir(parents=True, exist_ok=True)
    metrics = ChapterBaselineMetrics(
        chapter_number=3,
        chinese_char_count=100,
        dialogue_ratio=0.1,
        clean_gate_hits=1,
        repetition_ratio=0.12,
    )
    report = MultiChapterBenchmarkReport(
        dataset_name="demo",
        case_name="2_to_3_1ch",
        source_path="source.txt",
        candidate_dir="candidates",
        target_start_chapter=3,
        chapter_count=1,
        overall=0.5,
        drift=0.0,
        revival_status="warning",
        revival_issues=["chapter_3:clean_gate_hits"],
        chapter_scores=[
            ChapterBaselineScore(
                chapter_number=3,
                candidate_path="chapter_3.md",
                overall=0.5,
                length_score=0.5,
                rhythm_score=0.5,
                dialogue_score=0.5,
                marker_score=0.5,
                clean_score=0.5,
                repetition_score=0.5,
                reference_metrics=metrics,
                candidate_metrics=metrics,
                revival_gate_summary=ChapterRevivalGateSummary(
                    chinese_char_count=100,
                    dialogue_ratio=0.1,
                    clean_prose_status="fail",
                    clean_gate_hits=1,
                    repetition_ratio=0.12,
                    overall_issue="clean_gate_hits",
                ),
                issues=["clean_gate_hits"],
            )
        ],
        report_json_path=str(report_dir / "multi_chapter_report.json"),
        report_markdown_path=str(report_dir / "multi_chapter_report.md"),
    )
    (report_dir / "multi_chapter_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")

    summaries = manager.list_benchmarks()
    detail = manager.get_benchmark("demo", "2_to_3_1ch")

    assert summaries[0].winner == "warning"
    assert detail.revival_status == "warning"
    assert detail.revival_issues == ["第3章：clean_gate_hits"]
    assert detail.multi_chapter_scores[0]["revival_gate_summary"]["clean_prose_status"] == "fail"


def test_web_run_manager_builds_run_settings_with_model_overrides(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    settings.web_model_options = "deepseek/deepseek-v4-flash,openai/gpt-4.1-mini"
    manager = WebRunManager(settings)

    request = WebRunRequest(
        style_model="openai/gpt-4.1-mini",
        plot_model="openai/gpt-4.1-mini",
        draft_model="deepseek/deepseek-v4-flash",
        quality_model="deepseek/deepseek-v4-flash",
        lightrag_model_name="openai/gpt-4.1-mini",
    )

    runtime = manager.get_runtime_config()
    run_settings = manager._settings_for_request(
        request,
        WebRuntimeApiOverride(
            api_base_url="https://openrouter.ai/api/v1",
            api_key="sk-demo",
            wire_api="responses",
        ),
    )

    assert "openai/gpt-4.1-mini" in runtime.model_options
    assert runtime.api_base_url == "https://api.deepseek.com"
    assert runtime.wire_api == "chat"
    assert run_settings.models.style_model == "openai/gpt-4.1-mini"
    assert run_settings.models.plot_model == "openai/gpt-4.1-mini"
    assert run_settings.models.lightrag_model_name == "openai/gpt-4.1-mini"
    assert run_settings.runtime_api_base_url == "https://openrouter.ai/api/v1"
    assert run_settings.runtime_api_key == "sk-demo"
    assert run_settings.runtime_wire_api == "responses"
    assert settings.models.style_model == "deepseek/deepseek-v4-flash"
    assert settings.runtime_api_key is None


def test_web_run_manager_lists_examples(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)

    examples = manager.list_examples()

    assert examples[0].id == "sample_novel"
    assert examples[0].input_filename == "sample_novel.txt"
    assert "首次打开就能试跑" in examples[0].description
    assert examples[0].source_excerpt is not None


def test_web_run_manager_backfills_source_preview_for_persisted_legacy_run(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    input_path = settings.web_uploads_dir / "legacy.txt"
    input_path.write_text(
        "第一章 雨夜\n\n沈照听见门外马蹄声。\n\n院中风灯摇晃不定。",
        encoding="utf-8",
    )
    run = WebRunDetail(
        id="legacy-run",
        status="completed",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        session_name="legacy",
        input_filename="legacy.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=5, completed_steps=5, message="运行完成"),
        input_path=str(input_path),
        output_paths=["chapter_1.md"],
        latest_output_preview="示例正文",
    )
    (settings.web_runs_dir / "legacy-run.json").write_text(
        run.model_dump_json(indent=2),
        encoding="utf-8",
    )

    manager = WebRunManager(settings)
    detail = manager.get_run("legacy-run")

    assert detail.latest_source_preview_label == "原文断点"
    assert "院中风灯摇晃不定" in (detail.latest_source_preview or "")


def test_web_run_manager_gets_builtin_example_detail(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)

    example = manager.get_example("sample_novel")

    assert example.id == "sample_novel"
    assert "沈照" in example.text_content
    assert example.trial_limit_note is not None


def test_manuscript_upload_preserves_windows_paragraph_breaks(tmp_path: Path) -> None:
    manager = WebRunManager(build_settings(tmp_path))
    original = "第一章 雨夜追魂\r\n\r\n雨又大了。\r\n第二章 旧友来访\r\n"
    path, _ = manager.save_uploaded_text("雨夜追魂.txt", original.encode("gb18030"))
    assert path.read_bytes() == original.encode("utf-8")


def test_web_run_manager_reads_full_source_text(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    input_path = settings.web_uploads_dir / "demo.txt"
    input_text = "第一章 雨夜追魂\n\n沈照站在义庄门口。\n\n门外雷声炸响。"
    input_path.write_text(input_text, encoding="utf-8")

    run = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        session_name="demo-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        progress=WebRunProgress(total_steps=5, completed_steps=5),
        input_path=str(input_path),
    )
    manager._runs["run-1"] = run

    source = manager.get_run_source_text("run-1")

    assert source.input_filename == "demo.txt"
    assert source.text_content == input_text
    assert source.character_count == len(input_text)


def test_web_run_manager_builds_public_showcase_from_builtin_fallback(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)

    showcase = manager.get_public_showcase()

    assert showcase is not None
    assert showcase.title == "红楼梦第120回 · source-voice 回归"
    assert showcase.source_label == "红楼梦前80回断点 · 公版原文片段"
    assert "红楼梦第120回" in showcase.output_label
    assert "话说宝玉" in showcase.output_excerpt


def test_web_run_manager_builds_public_showcase_from_red_chamber_sample(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)

    sample_path = settings.input_dir / "hongloumeng_public_excerpt.txt"
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    sample_path.write_text(
        "第八十回末段\n\n迎春方哭哭啼啼的在王夫人房中诉委曲。\n\n终不知端的，且听下回分解。",
        encoding="utf-8",
    )
    output_dir = settings.output_dir / "hongloumeng-showcase"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "chapter_120.md").write_text(
        "## 第一百二十回\n\n话说宝玉自晴雯去后，终日恍恍惚惚。\n\n园中草木皆带衰败之色。",
        encoding="utf-8",
    )
    session_dir = settings.sessions_dir / "hongloumeng-showcase"
    session_dir.mkdir(parents=True, exist_ok=True)
    (session_dir / "chapter_120_evaluation.json").write_text(
        ChapterEvaluation(
            chapter_number=120,
            score=EvaluationScore(
                continuity_score=0.9,
                character_score=0.48,
                world_consistency_score=0.9,
                novelty_score=0.8,
                arc_progress_score=0.95,
            ),
            summary="推进稳定。",
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "chapter_120_brief.json").write_text(
        ChapterBrief(chapter_number=120, chapter_goal="承接迎春归宁受苦").model_dump_json(indent=2),
        encoding="utf-8",
    )

    showcase = manager.get_public_showcase()

    assert showcase is not None
    assert showcase.title == "红楼梦第120回 · source-voice 回归"
    assert showcase.source_label == "红楼梦前80回断点 · 公版原文片段"
    assert "红楼梦第120回" in showcase.output_label
    assert showcase.chapter_goal == "承接迎春归宁受苦"
    assert showcase.evaluation_summary == "推进稳定。"
    assert showcase.continuity_score == 0.9


def test_web_run_manager_starts_builtin_example_without_disk_sample(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    captured: dict[str, object] = {}

    def fake_schedule(run_id: str, run_settings: AppSettings | None = None) -> None:
        captured["run_id"] = run_id
        captured["run_settings"] = run_settings

    manager._schedule_run = fake_schedule  # type: ignore[method-assign]

    summary = manager.start_example_run(
        example_id="sample_novel",
        request=WebRunRequest(chapters=1, start_chapter=1),
    )

    assert summary.input_filename == "sample_novel.txt"
    assert summary.session_name.startswith("sample_novel-")
    assert summary.session_name != "sample_novel-demo"
    uploaded_files = list(settings.web_uploads_dir.glob("sample_novel-*.txt"))
    assert len(uploaded_files) == 1
    assert "沈照" in uploaded_files[0].read_text(encoding="utf-8")


def test_web_run_manager_loads_precomputed_example_preview_run(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)

    input_path = settings.input_dir / "sample_novel.txt"
    input_path.parent.mkdir(parents=True, exist_ok=True)
    input_path.write_text(
        "第一章 雨夜追魂\n\n沈照站在义庄门口。\n\n门外雷声炸响。\n\n铺门已经被人一脚踹开。",
        encoding="utf-8",
    )
    session_dir = settings.sessions_dir / "sample_novel-demo"
    session_dir.mkdir(parents=True, exist_ok=True)
    output_dir = settings.output_dir / "sample_novel-demo"
    output_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = session_dir / "stage1_snapshot.json"
    snapshot_path.write_text(
        ExtractionSnapshot(
            style_profile=StyleProfile(summary="冷峻悬疑"),
            story_state=StoryWorldState(summary="旧案被重新翻起"),
        ).model_dump_json(indent=2),
        encoding="utf-8",
    )
    output_path = output_dir / "chapter_1.md"
    output_path.write_text(
        "## 第一章\n\n雨停了。\n\n沈照反手闩上门。\n\n他们终于在旧货栈碰头。",
        encoding="utf-8",
    )
    (session_dir / "chapter_1_brief.json").write_text(
        ChapterBrief(chapter_number=1, chapter_goal="先推进冲突").model_dump_json(indent=2),
        encoding="utf-8",
    )
    (session_dir / "chapter_1_evaluation.json").write_text(
        ChapterEvaluation(chapter_number=1, summary="推进稳定。").model_dump_json(indent=2),
        encoding="utf-8",
    )
    manifest = PipelineRunResult(
        session_name="sample_novel-demo",
        input_path=str(input_path),
        stage1_snapshot_path=str(snapshot_path),
        index_result=IndexingResult(
            source_path=str(input_path),
            chunk_count=4,
            character_count=len(input_path.read_text(encoding="utf-8")),
        ),
        chapters=[
            ChapterRunResult(
                chapter_number=1,
                skeleton_path=str(session_dir / "chapter_1_skeleton.json"),
                draft_path=str(session_dir / "chapter_1_draft.md"),
                output_path=str(output_path),
                chapter_goal="先推进冲突",
            )
        ],
    )
    (session_dir / "run_manifest.json").write_text(
        manifest.model_dump_json(indent=2),
        encoding="utf-8",
    )

    summary = manager.load_example_preview_run(example_id="sample_novel")
    detail = manager.get_run(summary.id)

    assert summary.id == "example-preview-sample_novel"
    assert detail.status == "completed"
    assert detail.session_name == "sample_novel-demo"
    assert detail.request.use_existing_index is True
    assert detail.progress.message == "已加载预计算样例结果"
    assert detail.latest_source_preview_label == "原文断点"
    assert "铺门已经被人一脚踹开" in (detail.latest_source_preview or "")
    assert "雨停了" in (detail.latest_output_preview or "")
    assert detail.latest_chapter_brief["chapter_goal"] == "先推进冲突"

    full_text = "雨落青石。\n" * 1500
    output_path.write_text(full_text, encoding="utf-8")
    assert manager.get_run_latest_output_text(summary.id) == full_text


def test_failed_chapter_remains_reviewable_without_publishing_it(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient
    from webapp.app import create_app

    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    client = TestClient(create_app(settings, manager))
    now = datetime.now(timezone.utc)
    source = settings.input_dir / "novel.txt"
    source.write_text("第二章 旧友来访", encoding="utf-8")
    session = settings.sessions_dir / "novel"
    session.mkdir()
    draft = "第三章\n\n" + "外头雨停了。\n" * 1200
    (session / "chapter_3_revival_candidate.md").write_text(draft, encoding="utf-8")
    manager._runs["work"] = WebRunDetail(
        id="work", status="generating", created_at=now, updated_at=now,
        input_filename=source.name, input_path=str(source), session_name="novel",
        request=WebRunRequest(start_chapter=3), progress=WebRunProgress(total_steps=4),
    )
    for _ in range(6):
        manager._append_log("work", "正在生成")
    running = client.get("/api/runs/work").json()
    assert running["status"] == "generating" and running["progress"]["percent"] < 100
    assert client.get("/api/runs/work/latest-candidate-text").status_code == 404
    result = PipelineRunResult(
        session_name="novel", input_path=str(source),
        stage1_snapshot_path=str(session / "stage1_snapshot.json"),
        index_result=IndexingResult(source_path=str(source), chunk_count=2, character_count=1000),
        chapters=[ChapterRunResult(chapter_number=3, skeleton_path="outline", status="failed_blind_judge")],
        status="failed",
    )
    manager._populate_outputs("work", result)
    failed = client.get("/api/runs/work").json()
    assert "盲测" in failed["error_message"]
    assert failed["latest_candidate_preview"] == draft[:6000]
    assert failed["latest_output_preview"] is None
    assert client.get("/api/runs/work/latest-output-text").status_code == 404
    assert client.get("/api/runs/work/latest-candidate-text").json()["text_content"] == draft


def test_bundled_preview_opens_without_a_session_or_model_key(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient
    from webapp.app import create_app

    settings = build_settings(tmp_path)
    client = TestClient(create_app(settings, WebRunManager(settings)))
    opened = client.post("/api/examples/sample_novel/preview-run")
    assert opened.status_code == 201
    run_id = opened.json()["id"]
    assert "沈照" in client.get(f"/api/runs/{run_id}/source-text").json()["text_content"]
    excerpt = client.get(f"/api/runs/{run_id}/latest-output-text").json()["text_content"]
    assert "旧货栈" in excerpt
    assert client.get(f"/api/runs/{run_id}").json()["trust_report"] is None
    assert client.post("/api/examples/sample_novel/preview-run").json()["id"] == run_id
    assert WebRunManager(settings).get_run_latest_output_text(run_id) == excerpt


def test_web_run_manager_preserves_explicit_example_session_name(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    captured: dict[str, object] = {}

    def fake_schedule(run_id: str, run_settings: AppSettings | None = None) -> None:
        captured["run_id"] = run_id
        captured["run_settings"] = run_settings

    manager._schedule_run = fake_schedule  # type: ignore[method-assign]

    summary = manager.start_example_run(
        example_id="sample_novel",
        request=WebRunRequest(session_name="manual-preview-check", chapters=1, start_chapter=1),
    )

    assert summary.session_name == "manual-preview-check"


def test_web_run_manager_uses_previous_output_as_source_preview_for_later_chapter(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    input_path = settings.web_uploads_dir / "demo.txt"
    input_path.write_text("第一章 原文", encoding="utf-8")
    session_dir = settings.sessions_dir / "demo-session"
    session_dir.mkdir(parents=True, exist_ok=True)
    output_dir = settings.output_dir / "demo-session"
    output_dir.mkdir(parents=True, exist_ok=True)
    chapter_1_output = output_dir / "chapter_1.md"
    chapter_2_output = output_dir / "chapter_2.md"
    chapter_1_output.write_text(
        "# 第一章\n\n沈照在门前停住。\n\n铜扣还在掌心发凉。",
        encoding="utf-8",
    )
    chapter_2_output.write_text("# 第二章\n\n顾行舟推门而入。", encoding="utf-8")
    snapshot_path = session_dir / "stage1_snapshot.json"
    snapshot_path.write_text(
        '{"style_profile":{"summary":"测试风格"},"story_state":{"summary":"测试故事"}}',
        encoding="utf-8",
    )

    run = WebRunDetail(
        id="run-1",
        status="completed",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        session_name="demo-session",
        input_filename="demo.txt",
        request=WebRunRequest(chapters=2, start_chapter=1),
        progress=WebRunProgress(total_steps=5, completed_steps=5),
        input_path=str(input_path),
        stage1_snapshot_path=str(snapshot_path),
    )
    manager._runs["run-1"] = run

    manager._populate_outputs(
        "run-1",
        type(
            "PipelineResult",
            (),
            {
                "session_name": "demo-session",
                "stage1_snapshot_path": str(snapshot_path),
                "chapters": [
                    type(
                        "ChapterResult",
                        (),
                        {
                            "chapter_number": 1,
                            "status": "completed",
                            "chapter_goal": "起冲突",
                            "output_path": str(chapter_1_output),
                            "quality_report": None,
                            "consistency_report": None,
                            "elapsed_seconds": 1.0,
                            "skeleton_path": None,
                            "draft_path": None,
                        },
                    )(),
                    type(
                        "ChapterResult",
                        (),
                        {
                            "chapter_number": 2,
                            "status": "completed",
                            "chapter_goal": "推剧情",
                            "output_path": str(chapter_2_output),
                            "quality_report": None,
                            "consistency_report": None,
                            "elapsed_seconds": 1.0,
                            "skeleton_path": None,
                            "draft_path": None,
                        },
                    )(),
                ],
                "total_usage": type(
                    "Usage",
                    (),
                    {
                        "calls": 0,
                        "total_tokens": 0,
                        "total_cost_usd": 0.0,
                    },
                )(),
            },
        )(),
    )

    detail = manager.get_run("run-1")

    assert detail.latest_source_preview_label == "上文衔接"
    assert "铜扣还在掌心发凉" in (detail.latest_source_preview or "")


def test_web_run_manager_reuses_background_event_loop(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    input_path = settings.web_uploads_dir / "demo.txt"
    input_path.write_text("第一章 测试", encoding="utf-8")

    loop_ids: list[int] = []
    finished = threading.Event()

    async def fake_run_pipeline(
        self: WebRunManager,
        run_id: str,
        run_settings: AppSettings | None = None,
    ) -> None:
        loop_ids.append(id(asyncio.get_running_loop()))
        assert run_settings is not None
        current = self.get_run(run_id)
        self._update_run(
            run_id,
            status="completed",
            progress=current.progress.model_copy(
                update={
                    "completed_steps": current.progress.total_steps,
                    "message": "运行完成",
                }
            ),
        )
        if len(loop_ids) == 2:
            finished.set()

    manager._run_pipeline_async = fake_run_pipeline.__get__(manager, WebRunManager)

    manager.start_run(
        input_path=input_path,
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
    )
    manager.start_run(
        input_path=input_path,
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
    )

    assert finished.wait(timeout=2)
    assert len(loop_ids) == 2
    assert len(set(loop_ids)) == 1


def test_web_run_manager_does_not_persist_runtime_api_override(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    manager = WebRunManager(settings)
    input_path = settings.web_uploads_dir / "demo.txt"
    input_path.write_text("第一章 测试", encoding="utf-8")

    captured: dict[str, AppSettings] = {}

    def fake_schedule(run_id: str, run_settings: AppSettings | None = None) -> None:
        captured["run_id"] = run_id
        captured["settings"] = run_settings

    manager._schedule_run = fake_schedule  # type: ignore[method-assign]

    summary = manager.start_run(
        input_path=input_path,
        input_filename="demo.txt",
        request=WebRunRequest(chapters=1, start_chapter=1),
        runtime_api_override=WebRuntimeApiOverride(
            api_base_url="https://openrouter.ai/api/v1",
            api_key="sk-demo",
            wire_api="responses",
        ),
    )

    persisted = (settings.web_runs_dir / f"{summary.id}.json").read_text(encoding="utf-8")

    assert "sk-demo" not in persisted
    assert "openrouter.ai" not in persisted
    assert captured["settings"].runtime_api_key == "sk-demo"
    assert captured["settings"].runtime_wire_api == "responses"
