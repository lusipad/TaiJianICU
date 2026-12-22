from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from config.settings import AppSettings
from core.models.revival import DirectorIntentTranslation, RevivalTrustReport
from webapp.app import create_app
from webapp.models import (
    WebDirectorPlan,
    WebDirectorPlanChapterItem,
    WebDirectorPlanUpdate,
    WebExampleDetail,
    WebBenchmarkDetail,
    WebExampleSummary,
    WebPublicShowcase,
    WebArcSelectionRequest,
    WebBlindChallengeRatingRequest,
    WebRuntimeConnectionTestRequest,
    WebRuntimeConnectionTestResult,
    WebRuntimeApiOverride,
    WebRunDetail,
    WebRunProgress,
    WebRunRequest,
    WebRunSourceText,
    WebRunSummary,
    WebTrustRevisionNotesUpdate,
)


class FakeRunManager:
    def __init__(self):
        now = datetime.now(timezone.utc)
        self.detail = WebRunDetail(
            id="run-1",
            status="completed",
            created_at=now,
            updated_at=now,
            session_name="demo-session",
            input_filename="demo.txt",
            request=WebRunRequest(chapters=1, start_chapter=1),
            progress=WebRunProgress(total_steps=5, completed_steps=5, message="运行完成"),
            log_messages=["阶段1：索引与风格分析", "运行完成"],
            input_path="demo.txt",
            output_paths=["chapter_1.md"],
            latest_source_preview_label="原文断点",
            latest_source_preview="示例原文",
            latest_output_preview="示例正文",
        )
        self.start_calls = 0
        self.revival_start_calls = 0
        self.arc_selection_calls = 0
        self.blind_rating_calls = 0
        self.preview_calls = 0
        self.director_plan_get_calls = 0
        self.director_plan_save_calls = 0
        self.director_constraints_get_calls = 0
        self.director_constraints_save_calls = 0
        self.trust_revision_notes_save_calls = 0
        self.trust_revision_run_calls = 0
        self.connection_test_calls = 0
        self.last_request = None
        self.last_runtime_api_override = None

    def list_runs(self):
        return [WebRunSummary.model_validate(self.detail.model_dump(mode="json"))]

    def get_runtime_config(self):
        return {
            "style_model": "deepseek/deepseek-v4-flash",
            "plot_model": "deepseek/deepseek-v4-flash",
            "draft_model": "deepseek/deepseek-v4-flash",
            "quality_model": "deepseek/deepseek-v4-flash",
            "lightrag_model_name": "deepseek-v4-flash",
            "api_base_url": "https://api.deepseek.com",
            "wire_api": "chat",
            "model_options": [
                "deepseek/deepseek-v4-flash",
                "deepseek/deepseek-v4-pro",
                "openai/gpt-4.1-mini",
            ],
        }

    def list_benchmarks(self):
        return [
            {
                "dataset_name": "demo",
                "case_name": "1_to_2",
                "target_chapter_number": 2,
                "prefix_chapter_count": 1,
                "winner": "system",
                "confidence": 0.9,
                "report_json_path": "benchmark_report.json",
                "report_markdown_path": "benchmark_report.md",
            }
        ]

    def list_examples(self):
        return [
            WebExampleSummary(
                id="sample_novel",
                title="原创悬疑样例",
                description="仓库内原创短篇样例，首次打开就能试跑，不依赖你先上传文件。",
                input_filename="sample_novel.txt",
                recommended_goal_hint="先推进主角与尾随者的正面碰撞，再回收一个旧伏笔。",
                source_excerpt="第一章 雨夜追魂",
                usage_hint="可以先快速试看预计算结果；如果要测试当前 endpoint / Key 和模型配置，再按当前配置重跑。",
                trial_limit_note="快速试看不消耗额度；按当前配置重跑在使用部署默认 Key 时按单 IP 限流。",
            )
        ]

    def get_example(self, example_id: str):
        assert example_id == "sample_novel"
        return WebExampleDetail(
            id="sample_novel",
            title="原创悬疑样例",
            description="仓库内原创短篇样例，首次打开就能试跑，不依赖你先上传文件。",
            input_filename="sample_novel.txt",
            recommended_goal_hint="先推进主角与尾随者的正面碰撞，再回收一个旧伏笔。",
            source_excerpt="第一章 雨夜追魂",
            usage_hint="可以先快速试看预计算结果；如果要测试当前 endpoint / Key 和模型配置，再按当前配置重跑。",
            trial_limit_note="快速试看不消耗额度；按当前配置重跑在使用部署默认 Key 时按单 IP 限流。",
            text_content="第一章 雨夜追魂\n\n沈照站在义庄门口。",
        )

    def load_example_preview_run(self, *, example_id: str):
        assert example_id == "sample_novel"
        self.preview_calls += 1
        preview_detail = self.detail.model_copy(
            update={
                "id": "example-preview-sample_novel",
                "session_name": "sample_novel-demo",
                "request": self.detail.request.model_copy(update={"use_existing_index": True}),
                "progress": self.detail.progress.model_copy(update={"message": "已加载预计算样例结果"}),
            }
        )
        return WebRunSummary.model_validate(preview_detail.model_dump(mode="json"))

    def get_public_showcase(self):
        return WebPublicShowcase(
            title="红楼梦第120回 · source-voice 回归",
            source_label="红楼梦前80回断点 · 公版原文片段",
            source_excerpt="迎春方哭哭啼啼的在王夫人房中诉委曲。",
            output_label="红楼梦第120回 · AI 续写片段",
            output_excerpt="话说宝玉自晴雯去后，终日恍恍惚惚。",
            chapter_goal="承接迎春归宁受苦与大观园离散，推进第120回末段声口验证。",
            evaluation_summary="推进稳定。",
            continuity_score=0.9,
            character_score=0.48,
            world_consistency_score=0.9,
            novelty_score=0.8,
            arc_progress_score=0.95,
        )

    def get_benchmark(self, dataset_name: str, case_name: str):
        assert dataset_name == "demo"
        assert case_name == "1_to_2"
        return WebBenchmarkDetail(
            dataset_name="demo",
            case_name="1_to_2",
            target_chapter_number=2,
            prefix_chapter_count=1,
            winner="system",
            confidence=0.9,
            report_json_path="benchmark_report.json",
            report_markdown_path="benchmark_report.md",
            system_output_path="system.md",
            baseline_output_path="baseline.md",
            reference_path="reference.md",
            pairwise_reasoning=["更稳"],
            system_score=0.85,
            baseline_score=0.6,
            system_summary="更稳",
            baseline_summary="一般",
            system_strengths=["剧情推进稳"],
            baseline_strengths=["语言顺"],
            system_weaknesses=["爆点稍弱"],
            baseline_weaknesses=["偏离原著"],
            system_elapsed_seconds=12.3,
            baseline_elapsed_seconds=8.4,
            total_cost_usd=0.12,
            total_tokens=1234,
        )

    def get_run(self, run_id: str):
        assert run_id == "run-1"
        return self.detail

    def get_run_source_text(self, run_id: str):
        assert run_id == "run-1"
        return WebRunSourceText(
            input_filename="demo.txt",
            text_content="第一章 雨夜追魂\n\n沈照站在义庄门口。",
            character_count=18,
        )

    def get_director_plan(self, run_id: str):
        assert run_id == "run-1"
        self.director_plan_get_calls += 1
        return WebDirectorPlan(
            session_name="demo-session",
            updated_at=datetime.now(timezone.utc),
            summary="接下来两章先稳住人物声口，再推进旧案。",
            chapter_window_start=1,
            chapter_window_end=2,
            notes="导演备注",
            chapter_queue=[
                WebDirectorPlanChapterItem(
                    chapter_number=1,
                    title="雨夜追魂",
                    goal="把沈照逼到义庄门口",
                    status="done",
                    notes="已完成",
                )
            ],
        )

    def save_director_plan(self, run_id: str, request: WebDirectorPlanUpdate):
        assert run_id == "run-1"
        self.director_plan_save_calls += 1
        self.last_request = request
        return WebDirectorPlan(
            session_name="demo-session",
            updated_at=datetime.now(timezone.utc),
            summary=request.summary,
            chapter_window_start=request.chapter_window_start,
            chapter_window_end=request.chapter_window_end,
            notes=request.notes,
            chapter_queue=request.chapter_queue,
        )

    def get_director_constraints(self, run_id: str):
        assert run_id == "run-1"
        self.director_constraints_get_calls += 1
        return DirectorIntentTranslation(
            raw_intent="推进关系变化",
            internalized_actions=["旧物触发言语有异"],
            scene_constraints=["不可直写解释"],
            forbidden_leaks=["关系变化"],
            style_register=["话少"],
            status="generated",
        )

    def save_director_constraints(self, run_id: str, request: DirectorIntentTranslation):
        assert run_id == "run-1"
        self.director_constraints_save_calls += 1
        self.last_request = request
        return request.model_copy(update={"status": "user_edited"})

    def save_trust_revision_notes(self, run_id: str, request: WebTrustRevisionNotesUpdate):
        assert run_id == "run-1"
        self.trust_revision_notes_save_calls += 1
        self.last_request = request
        report = self.detail.trust_report or RevivalTrustReport(
            status="warning",
            summary="需要修订。",
            generated_at=datetime.now(timezone.utc),
        )
        self.detail = self.detail.model_copy(
            update={"trust_report": report.model_copy(update={"revision_notes": request.revision_notes})}
        )
        return self.detail

    def restart_revival_generation_from_revision_notes(self, run_id: str, request: WebTrustRevisionNotesUpdate):
        assert run_id == "run-1"
        self.trust_revision_run_calls += 1
        self.last_request = request
        self.detail = self.detail.model_copy(
            update={
                "status": "generating",
                "progress": self.detail.progress.model_copy(update={"message": "已保存修订提示，开始重新生成"}),
            }
        )
        return WebRunSummary.model_validate(self.detail.model_dump(mode="json"))

    async def test_runtime_connection(self, request: WebRuntimeConnectionTestRequest):
        self.connection_test_calls += 1
        self.last_request = request
        return WebRuntimeConnectionTestResult(
            ok=True,
            model=request.model or "deepseek/deepseek-v4-flash",
            wire_api=request.wire_api or "chat",
            response_preview="连接成功",
        )

    def save_uploaded_text(self, filename: str, content: bytes):
        return Path("demo.txt"), "demo"

    def start_run(
        self,
        *,
        input_path: Path,
        input_filename: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ):
        self.start_calls += 1
        self.last_request = request
        self.last_runtime_api_override = runtime_api_override
        return WebRunSummary.model_validate(self.detail.model_dump(mode="json"))

    def start_revival_analysis_run(
        self,
        *,
        input_path: Path,
        input_filename: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ):
        self.revival_start_calls += 1
        self.last_request = request
        self.last_runtime_api_override = runtime_api_override
        revival_detail = self.detail.model_copy(
            update={
                "status": "queued",
                "request": request,
            }
        )
        return WebRunSummary.model_validate(revival_detail.model_dump(mode="json"))

    def select_revival_arc(self, run_id: str, request: WebArcSelectionRequest):
        assert run_id == "run-1"
        self.arc_selection_calls += 1
        self.last_request = request
        return WebRunSummary.model_validate(
            self.detail.model_copy(update={"status": "generating"}).model_dump(mode="json")
        )

    def save_blind_challenge_rating(self, run_id: str, request: WebBlindChallengeRatingRequest):
        assert run_id == "run-1"
        self.blind_rating_calls += 1
        self.last_request = request
        return self.detail

    def start_example_run(
        self,
        *,
        example_id: str,
        request: WebRunRequest,
        runtime_api_override: WebRuntimeApiOverride | None = None,
    ):
        assert example_id == "sample_novel"
        self.start_calls += 1
        self.last_request = request
        self.last_runtime_api_override = runtime_api_override
        return WebRunSummary.model_validate(self.detail.model_dump(mode="json"))


def test_web_health_and_index() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ok"}
    response = client.get("/")
    assert response.status_code == 200
    assert "TaiJianICU" in response.text
    assert "让<span>故事</span>" in response.text
    assert 'href="/static/manuscript.html"' in response.text
    assert 'href="/studio/start#quickstart-sample"' in response.text
    assert 'href="/studio"' in response.text
    assert "https://github.com/lusipad/TaiJianICU/releases/latest" in response.text
    assert "TaiJianICU-windows-x64.zip" in response.text
    assert "TaiJianICU-macos-arm64.zip" in response.text
    assert "TaiJianICU-macos-x64.zip" in response.text
    assert "TaiJianICU.app" in response.text
    assert "红楼梦第120回" not in response.text
    studio = client.get("/studio")
    assert studio.status_code == 200
    assert "TaiJianICU Studio" in studio.text
    assert "工作流" in studio.text
    assert "资料库" in studio.text
    assert "工作台" in studio.text
    assert 'href="/static/manuscript.html"' in studio.text
    assert "在线续写" in studio.text
    assert 'id="open-manuscript-button"' in studio.text
    assert 'data-workbench-panel="start"' in studio.text
    assert 'data-workbench-panel="continue"' in studio.text
    assert 'data-workbench-panel="review"' in studio.text
    assert "阶段导演计划" in studio.text
    assert "章节队列" in studio.text
    assert "单章评审" in studio.text
    assert "资料库总览" in studio.text
    assert "世界观资料" in studio.text
    assert "API 配置" in studio.text
    assert "连接测试" in studio.text
    assert "id=\"director-plan-summary\"" in studio.text
    assert "id=\"director-plan-save-button\"" in studio.text
    assert "id=\"connection-test-button\"" in studio.text
    assert "id=\"connection-test-status\"" in studio.text
    assert "AI 生成的续写章节" in studio.text
    assert "拼接预览" in studio.text
    assert "导演人物走向" in studio.text
    assert 'id="blind-challenge"' in studio.text
    assert "studio-overview.png" not in studio.text
    assert "先读一段原创样例" in studio.text
    assert "按当前配置试跑样例" in studio.text
    assert "模型连接与运行参数" in studio.text
    assert "fonts.googleapis.com" not in studio.text
    styles = client.get("/static/styles.css")
    assert "studio.css?v=studio-workflow-v8" in styles.text
    favicon = client.get("/static/favicon.svg")
    assert favicon.status_code == 200
    assert "image/svg+xml" in favicon.headers["content-type"]


def test_studio_pages_are_split_by_route() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    expected_pages = {
        "/studio": "data-studio-page-link=\"overview\"",
        "/studio/start": "data-studio-page-link=\"start\"",
        "/studio/director": "data-studio-page-link=\"director\"",
        "/studio/chapters": "data-studio-page-link=\"chapters\"",
        "/studio/review": "data-studio-page-link=\"review\"",
        "/studio/world": "data-studio-page-link=\"world\"",
        "/studio/characters": "data-studio-page-link=\"characters\"",
        "/studio/threads": "data-studio-page-link=\"threads\"",
        "/studio/stats": "data-studio-page-link=\"stats\"",
        "/studio/artifacts": "data-studio-page-link=\"artifacts\"",
        "/studio/settings": "data-studio-page-link=\"settings\"",
    }

    for path, marker in expected_pages.items():
        response = client.get(path)
        assert response.status_code == 200
        assert marker in response.text

    assert client.get("/studio/missing").status_code == 404


def test_studio_library_pages_have_distinct_content_surfaces() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    studio = client.get("/studio/world")

    assert studio.status_code == 200
    assert 'id="world-library"' in studio.text
    assert 'id="library-overview"' in studio.text
    assert 'data-library-panel="overview"' in studio.text
    assert 'data-library-card="world"' in studio.text
    assert 'data-library-card="characters"' in studio.text
    assert 'data-library-card="threads"' in studio.text
    assert 'data-library-card="stats"' in studio.text
    assert 'data-library-card="artifacts"' in studio.text
    assert 'id="characters-library"' in studio.text
    assert 'id="threads-library"' in studio.text
    assert 'id="canon-fact-list"' in studio.text
    assert 'id="faction-list"' in studio.text
    assert 'id="character-state-list"' in studio.text
    assert 'id="character-voice-list"' in studio.text
    assert 'id="open-thread-list"' in studio.text
    assert 'id="advanced-thread-list"' in studio.text
    assert 'data-tab-panel="director world' not in studio.text
    assert 'data-tab-panel="review stats threads' not in studio.text
    assert 'id="run-form" class="config-panel page-section" data-page-section="start settings"' in studio.text


def test_studio_static_scripts_support_markdown_preview() -> None:
    script = (Path(__file__).resolve().parents[1] / "webapp" / "static" / "app.js").read_text(encoding="utf-8")

    assert "renderFencedCodeBlock" in script
    assert "markdown-preview-code" in script


def test_studio_static_assets_support_workflow_home() -> None:
    root = Path(__file__).resolve().parents[1]
    script = (root / "webapp" / "static" / "app.js").read_text(encoding="utf-8")
    styles = (root / "webapp" / "static" / "studio.css").read_text(encoding="utf-8")
    html = (root / "webapp" / "static" / "index.html").read_text(encoding="utf-8")

    assert "resetStudioScrollForPageChange" in script
    assert "legacyStudioHashRoutes" in script
    assert '"#quickstart-sample": "start"' in script
    assert '"/studio/start": "start"' in script
    assert "getPrimaryActionForRun" in script
    assert "renderLibraryOverview" in script
    assert "countPresentValues" in script
    assert "truncateText(summary || fallbackSummary, 92)" in script
    assert "emptyStatePageCopy" in script
    assert "applyEmptyStateCopy" in script
    assert "scrollActiveStudioNavIntoView" in script
    assert 'window.addEventListener("resize"' in script
    assert "setWorkspaceTab" not in script
    assert "workspaceTabs" not in script
    assert "先创建任务，才能制定阶段计划" in script
    assert "资料库会随任务自动生成" in script
    assert 'id="empty-state-title"' in html
    assert 'id="empty-example-button"' in html
    assert 'id="open-manuscript-button"' in html
    assert "library-home-grid" in styles
    assert "height: 182px" in styles
    assert "height: 142px" in styles
    assert "-webkit-line-clamp: 4" in styles
    assert "-webkit-line-clamp: 2" in styles
    assert "scrollbar-width: none" in styles
    assert ".studio-menu::-webkit-scrollbar" in styles
    assert ".workspace-tab" not in styles
    assert ".workspace-tabs" not in styles
    assert ".studio-tabs-row" not in styles
    assert 'data-page-section="overview director theater chapters review world characters threads stats artifacts"' in html
    assert 'data-studio-page-link="theater"' in html
    assert 'data-studio-page-link="start"' in html
    assert 'id="quickstart-sample"' in html
    assert 'data-page-section="start"' in html
    assert 'id="bring-your-own-api"' in html
    assert 'data-page-section="settings"' in html
    assert html.index('story-route.js?v=1') < html.index('honglou-film.js?v=audio-v2') < html.index('story-theater.js?v=film-v1')
    assert 'theater-film' in html and 'honglou-film.css' in html
    assert 'honglou-view.css' in html
    assert 'theater-audio.js?v=score-v1' in html
    assert 'honglou-atmosphere.js' in html
    assert 'app.js?v=studio-workflow-v10' in html
    assert ".empty-state::before" not in styles
    assert ".empty-state::after" not in styles
    assert "onboarding-overlay" not in html


def test_studio_static_scripts_wire_director_plan_and_connection_test() -> None:
    script = (Path(__file__).resolve().parents[1] / "webapp" / "static" / "app.js").read_text(encoding="utf-8")

    assert "loadDirectorPlan" in script
    assert "saveDirectorPlan" in script
    assert "renderTrustReport" in script
    assert "trustStatusClass" in script
    assert "sortTrustChecks" in script
    assert "buildTrustRevisionNotes" in script
    assert "renderTrustReportComparison" in script
    assert "comparableTrustStatusRank" in script
    assert "证据不足" in script
    assert "previous_trust_report" in script
    assert '"trust_report",\n    "previous_trust_report",' in script
    assert "TRUST_EVIDENCE_LABELS" in script
    assert "trust-report-hero" in script
    assert "trust-revision-notes" in script
    assert "saveTrustRevisionNotes" in script
    assert "runTrustRevision" in script
    assert "盲测评分已保存${trustLabel}" in script
    assert "/trust-report/revision-notes" in script
    assert "/trust-report/revision-run" in script
    assert "loadDirectorConstraints" in script
    assert "saveDirectorConstraints" in script
    assert "collectDirectorConstraints" in script
    assert "/director-plan" in script
    assert "/director-constraints" in script
    assert "/api/revival/runs" in script
    assert "testRuntimeConnection" in script
    assert "/api/runtime/connection-test" in script
    assert "renderWorldLibrary" in script
    assert "renderCharactersLibrary" in script
    assert "renderThreadsLibrary" in script
    assert "normalizeLibraryText" in script


def test_marketing_pages_are_split_by_route() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    expected_pages = {
        "/product": "从原稿到下一章",
        "/showcase": "红楼梦第120回",
        "/docs": "文档中心",
        "/about": "让你的故事，在你掌控下延续。",
    }

    for path, title in expected_pages.items():
        response = client.get(path)
        assert response.status_code == 200
        assert title in response.text
        assert "browser-chrome" not in response.text
        assert "/pricing" not in response.text
        assert "/studio#quickstart-sample" not in response.text
        assert "/studio/settings#quickstart-sample" not in response.text
        assert "定价" not in response.text

    assert client.get("/pricing").status_code == 404


def test_docs_page_explains_standalone_release_downloads() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/docs")

    assert response.status_code == 200
    assert 'id="standalone-download"' in response.text
    assert "TaiJianICU-windows-x64.zip" in response.text
    assert "TaiJianICU-macos-arm64.zip" in response.text
    assert "TaiJianICU-macos-x64.zip" in response.text
    assert "TaiJianICU.exe" in response.text
    assert "TaiJianICU.app" in response.text
    assert "DEEPSEEK_API_KEY" in response.text


def test_standalone_release_workflow_builds_windows_and_macos_assets() -> None:
    workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release-standalone.yml").read_text(
        encoding="utf-8"
    )
    windows_workflow = (
        Path(__file__).resolve().parents[1] / ".github" / "workflows" / "windows-standalone.yml"
    ).read_text(encoding="utf-8")
    build_script = (Path(__file__).resolve().parents[1] / "scripts" / "build_standalone.py").read_text(encoding="utf-8")

    assert "windows-latest" in workflow
    assert "macos-15" in workflow
    assert "macos-15-intel" in workflow
    assert "asset_name: TaiJianICU-windows-x64" in workflow
    assert "asset_name: TaiJianICU-macos-arm64" in workflow
    assert "asset_name: TaiJianICU-macos-x64" in workflow
    assert "${{ matrix.asset_name }}.zip" in workflow
    assert "gh release create" in workflow
    assert "gh release upload" in workflow
    assert "python scripts/build_standalone.py --python python" in workflow
    assert "dist/TaiJianICU.app" in workflow
    assert "shutil.make_archive" in workflow
    assert 'sys.platform == "win32"' in build_script
    assert 'else ":"' in build_script
    assert "PyInstaller" in build_script
    assert '"tiktoken"' in build_script
    assert '"--collect-submodules"' in build_script
    assert '"tiktoken_ext"' in build_script
    assert "'standalone', '--self-check'" in workflow
    assert "'standalone', '--self-check'" in windows_workflow
    assert "subprocess.run" in workflow
    assert "subprocess.run" in windows_workflow


def test_desktop_release_doc_points_to_release_assets() -> None:
    doc = (Path(__file__).resolve().parents[1] / "docs" / "user" / "desktop-release.md").read_text(encoding="utf-8")

    assert "TaiJianICU-windows-x64.zip" in doc
    assert "TaiJianICU-macos-arm64.zip" in doc
    assert "TaiJianICU-macos-x64.zip" in doc
    assert "TaiJianICU.exe" in doc
    assert "TaiJianICU.app" in doc
    assert "GitHub 最新 Release" in doc


def test_docs_readme_groups_public_docs_by_audience() -> None:
    docs_index = (Path(__file__).resolve().parents[1] / "docs" / "README.md").read_text(encoding="utf-8")

    assert "用户与发布" in docs_index
    assert "产品方向" in docs_index
    assert "工程与验证" in docs_index
    assert "历史归档" in docs_index
    assert "user/desktop-release.md" in docs_index
    assert "product/revival-roadmap.md" in docs_index
    assert "engineering/revival-validation-status.md" in docs_index
    assert "archive/DESIGN_V2.md" in docs_index


def test_readme_describes_web_studio_and_desktop_as_delivery_options() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")

    assert "作为网站运行" in readme
    assert "打包成 Windows / macOS 桌面应用" in readme
    assert "网站版" in readme
    assert "桌面版下载" in readme
    assert "当前产品形态以桌面版和 Studio 工作台为主" not in readme


def test_deepseek_defaults_use_current_v4_model_names() -> None:
    settings = AppSettings()
    env_example = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8")
    legacy_chat_model = "deepseek-" + "chat"
    legacy_reasoner_model = "deepseek-" + "reasoner"

    assert settings.models.style_model == "deepseek/deepseek-v4-flash"
    assert settings.models.plot_model == "deepseek/deepseek-v4-flash"
    assert settings.models.draft_model == "deepseek/deepseek-v4-flash"
    assert settings.models.quality_model == "deepseek/deepseek-v4-flash"
    assert settings.models.lightrag_model_name == "deepseek-v4-flash"
    assert "deepseek/deepseek-v4-pro" in env_example
    assert legacy_chat_model not in env_example
    assert legacy_reasoner_model not in env_example


def test_web_requires_basic_auth_when_password_configured() -> None:
    settings = AppSettings(TAIJIAN_WEB_PASSWORD="secret123")
    app = create_app(settings=settings, run_manager=FakeRunManager())
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    index_response = client.get("/")
    assert index_response.status_code == 401
    assert "Basic" in index_response.headers["www-authenticate"]

    authed_response = client.get("/", auth=("admin", "secret123"))
    assert authed_response.status_code == 200
    assert 'href="/static/manuscript.html"' in authed_response.text

    product_response = client.get("/product", auth=("admin", "secret123"))
    assert product_response.status_code == 200
    assert "从原稿到下一章" in product_response.text

    studio_response = client.get("/studio", auth=("admin", "secret123"))
    assert studio_response.status_code == 200
    assert "TaiJianICU Studio" in studio_response.text


def test_api_requires_basic_auth_when_password_configured() -> None:
    settings = AppSettings(TAIJIAN_WEB_PASSWORD="secret123")
    app = create_app(settings=settings, run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/runs")
    assert response.status_code == 401

    authed = client.get("/api/runs", auth=("admin", "secret123"))
    assert authed.status_code == 200
    assert authed.json()[0]["id"] == "run-1"


def test_create_run_rejects_non_txt_upload() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.post(
        "/api/runs",
        files={"file": ("demo.md", b"# nope", "text/markdown")},
        data={"chapters": "1", "start_chapter": "1"},
    )

    assert response.status_code == 422
    assert "txt" in response.json()["detail"]


def test_create_run_accepts_txt_upload() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/runs",
        files={"file": ("demo.txt", "第一章 测试".encode("utf-8"), "text/plain")},
        data={
            "chapters": "1",
            "start_chapter": "1",
            "planning_mode": "expansive",
            "new_character_budget": "2",
            "new_location_budget": "1",
            "new_faction_budget": "1",
            "skeleton_candidates": "2",
            "draft_candidates": "3",
            "style_model": "openai/gpt-4.1-mini",
            "plot_model": "openai/gpt-4.1-mini",
            "draft_model": "deepseek/deepseek-v4-flash",
            "quality_model": "deepseek/deepseek-v4-flash",
            "lightrag_model_name": "openai/gpt-4.1-mini",
            "api_base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-demo",
            "wire_api": "responses",
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == "run-1"
    assert response.json()["progress"]["percent"] == 100.0
    assert response.json()["progress"]["completed_label"] == "5/5"
    assert manager.start_calls == 1
    assert manager.last_request.planning_mode == "expansive"
    assert manager.last_request.new_character_budget == 2
    assert manager.last_request.new_location_budget == 1
    assert manager.last_request.new_faction_budget == 1
    assert manager.last_request.skeleton_candidates == 2
    assert manager.last_request.draft_candidates == 3
    assert manager.last_request.style_model == "openai/gpt-4.1-mini"
    assert manager.last_request.plot_model == "openai/gpt-4.1-mini"
    assert manager.last_request.lightrag_model_name == "openai/gpt-4.1-mini"
    assert manager.last_runtime_api_override == WebRuntimeApiOverride(
        api_base_url="https://openrouter.ai/api/v1",
        api_key="sk-demo",
        wire_api="responses",
    )


def test_create_revival_run_accepts_txt_upload() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/revival/runs",
        files={"file": ("demo.txt", "第一章 测试".encode("utf-8"), "text/plain")},
        data={
            "start_chapter": "1",
            "goal_hint": "推进人物弧光",
            "planning_mode": "balanced",
            "api_base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-demo",
            "wire_api": "responses",
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == "run-1"
    assert manager.revival_start_calls == 1
    assert manager.last_request.chapters == 1
    assert manager.last_request.goal_hint == "推进人物弧光"
    assert manager.last_runtime_api_override == WebRuntimeApiOverride(
        api_base_url="https://openrouter.ai/api/v1",
        api_key="sk-demo",
        wire_api="responses",
    )


def test_revival_arc_selection_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/revival/runs/run-1/arc-selection",
        json={"selected_option_id": "arc_a", "arc_options_digest": "digest", "user_note": "稳住节奏"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "generating"
    assert manager.arc_selection_calls == 1
    assert manager.last_request.selected_option_id == "arc_a"


def test_revival_blind_challenge_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/revival/runs/run-1/blind-challenge",
        json={
            "voice_match_score": 5,
            "rhythm_match_score": 4,
            "character_voice_score": 5,
            "notes": "像",
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == "run-1"
    assert manager.blind_rating_calls == 1
    assert manager.last_request.voice_match_score == 5


def test_get_runtime_config_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/config")

    assert response.status_code == 200
    assert response.json()["style_model"] == "deepseek/deepseek-v4-flash"
    assert response.json()["api_base_url"] == "https://api.deepseek.com"
    assert response.json()["wire_api"] == "chat"
    assert "openai/gpt-4.1-mini" in response.json()["model_options"]


def test_list_examples_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/examples")

    assert response.status_code == 200
    assert response.json()[0]["id"] == "sample_novel"


def test_get_public_showcase_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/showcase")

    assert response.status_code == 200
    assert response.json()["title"] == "红楼梦第120回 · source-voice 回归"
    assert response.json()["source_label"] == "红楼梦前80回断点 · 公版原文片段"


def test_get_example_detail_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/examples/sample_novel")

    assert response.status_code == 200
    assert response.json()["input_filename"] == "sample_novel.txt"
    assert "沈照" in response.json()["text_content"]


def test_create_example_preview_run_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post("/api/examples/sample_novel/preview-run")

    assert response.status_code == 201
    assert response.json()["id"] == "example-preview-sample_novel"
    assert response.json()["request"]["use_existing_index"] is True
    assert manager.preview_calls == 1


def test_get_run_endpoint_includes_source_preview() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/runs/run-1")

    assert response.status_code == 200
    assert response.json()["latest_source_preview_label"] == "原文断点"
    assert response.json()["latest_source_preview"] == "示例原文"


def test_get_run_source_text_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/runs/run-1/source-text")

    assert response.status_code == 200
    assert response.json()["input_filename"] == "demo.txt"
    assert "沈照站在义庄门口" in response.json()["text_content"]


def test_director_plan_endpoints() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    get_response = client.get("/api/runs/run-1/director-plan")
    save_response = client.post(
        "/api/runs/run-1/director-plan",
        json={
            "summary": "先铺压迫感，再回收旧线索。",
            "chapter_window_start": 1,
            "chapter_window_end": 3,
            "notes": "避免只堆设定。",
            "chapter_queue": [
                {
                    "chapter_number": 1,
                    "title": "雨夜追魂",
                    "goal": "逼主角进义庄",
                    "status": "writing",
                    "notes": "保持冷峻。",
                }
            ],
        },
    )

    assert get_response.status_code == 200
    assert get_response.json()["summary"].startswith("接下来两章")
    assert save_response.status_code == 200
    assert save_response.json()["summary"] == "先铺压迫感，再回收旧线索。"
    assert manager.director_plan_get_calls == 1
    assert manager.director_plan_save_calls == 1
    assert manager.last_request.chapter_queue[0].status == "writing"


def test_director_constraints_endpoints() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    get_response = client.get("/api/revival/runs/run-1/director-constraints")
    save_response = client.post(
        "/api/revival/runs/run-1/director-constraints",
        json={
            "raw_intent": "推进关系变化",
            "internalized_actions": ["旧物触发言语有异"],
            "scene_constraints": ["不可直写解释"],
            "forbidden_leaks": ["关系变化"],
            "style_register": ["话少"],
            "status": "generated",
            "warnings": [],
        },
    )

    assert get_response.status_code == 200
    assert get_response.json()["status"] == "generated"
    assert save_response.status_code == 200
    assert save_response.json()["status"] == "user_edited"
    assert manager.director_constraints_get_calls == 1
    assert manager.director_constraints_save_calls == 1
    assert manager.last_request.internalized_actions == ["旧物触发言语有异"]


def test_trust_revision_notes_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/revival/runs/run-1/trust-report/revision-notes",
        json={"revision_notes": ["补足章节长度。", "增加短句对白。"]},
    )

    assert response.status_code == 200
    assert response.json()["trust_report"]["revision_notes"] == ["补足章节长度。", "增加短句对白。"]
    assert manager.trust_revision_notes_save_calls == 1
    assert manager.last_request.revision_notes == ["补足章节长度。", "增加短句对白。"]


def test_trust_revision_run_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/revival/runs/run-1/trust-report/revision-run",
        json={"revision_notes": ["补足章节长度。", "增加短句对白。"]},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "generating"
    assert response.json()["progress"]["message"] == "已保存修订提示，开始重新生成"
    assert manager.trust_revision_run_calls == 1
    assert manager.last_request.revision_notes == ["补足章节长度。", "增加短句对白。"]


def test_runtime_connection_test_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/runtime/connection-test",
        json={
            "api_base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-demo",
            "wire_api": "responses",
            "model": "openai/gpt-4.1-mini",
        },
    )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["model"] == "openai/gpt-4.1-mini"
    assert response.json()["wire_api"] == "responses"
    assert response.json()["response_preview"] == "连接成功"
    assert manager.connection_test_calls == 1
    assert manager.last_request.api_base_url == "https://openrouter.ai/api/v1"


def test_create_example_run_endpoint() -> None:
    manager = FakeRunManager()
    app = create_app(settings=AppSettings(), run_manager=manager)
    client = TestClient(app)

    response = client.post(
        "/api/examples/sample_novel/runs",
        data={
            "chapters": "1",
            "start_chapter": "1",
            "draft_model": "deepseek/deepseek-v4-flash",
            "api_base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-demo",
            "wire_api": "responses",
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == "run-1"
    assert manager.start_calls == 1
    assert manager.last_request.draft_model == "deepseek/deepseek-v4-flash"
    assert manager.last_runtime_api_override == WebRuntimeApiOverride(
        api_base_url="https://openrouter.ai/api/v1",
        api_key="sk-demo",
        wire_api="responses",
    )


def test_create_example_run_rate_limited_by_ip() -> None:
    manager = FakeRunManager()
    settings = AppSettings(
        TAIJIAN_WEB_EXAMPLE_RUNS_PER_IP=1,
        TAIJIAN_WEB_EXAMPLE_WINDOW_SECONDS=3600,
    )
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    first = client.post("/api/examples/sample_novel/runs", data={"chapters": "1", "start_chapter": "1"})
    second = client.post("/api/examples/sample_novel/runs", data={"chapters": "1", "start_chapter": "1"})

    assert first.status_code == 201
    assert second.status_code == 429
    assert "endpoint / Key" in second.json()["detail"]


def test_create_example_run_with_custom_key_bypasses_trial_rate_limit() -> None:
    manager = FakeRunManager()
    settings = AppSettings(
        TAIJIAN_WEB_EXAMPLE_RUNS_PER_IP=1,
        TAIJIAN_WEB_EXAMPLE_WINDOW_SECONDS=3600,
    )
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    first = client.post(
        "/api/examples/sample_novel/runs",
        data={"chapters": "1", "start_chapter": "1", "api_key": "sk-user"},
    )
    second = client.post(
        "/api/examples/sample_novel/runs",
        data={"chapters": "1", "start_chapter": "1", "api_key": "sk-user"},
    )

    assert first.status_code == 201
    assert second.status_code == 201


def test_create_run_rejects_invalid_api_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.post(
        "/api/runs",
        files={"file": ("demo.txt", "第一章 测试".encode("utf-8"), "text/plain")},
        data={
            "chapters": "1",
            "start_chapter": "1",
            "api_base_url": "not-a-url",
        },
    )

    assert response.status_code == 422
    assert "endpoint" in response.json()["detail"]


def test_create_run_rejects_invalid_wire_api() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.post(
        "/api/runs",
        files={"file": ("demo.txt", "第一章 测试".encode("utf-8"), "text/plain")},
        data={
            "chapters": "1",
            "start_chapter": "1",
            "wire_api": "assistants",
        },
    )

    assert response.status_code == 422
    assert "Wire API" in response.json()["detail"]


def test_list_benchmarks_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/benchmarks")

    assert response.status_code == 200
    assert response.json()[0]["dataset_name"] == "demo"


def test_get_benchmark_endpoint() -> None:
    app = create_app(settings=AppSettings(), run_manager=FakeRunManager())
    client = TestClient(app)

    response = client.get("/api/benchmarks/demo/1_to_2")

    assert response.status_code == 200
    assert response.json()["system_summary"] == "更稳"
