from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from config.settings import AppSettings
from core.llm.litellm_client import LLMTextResponse
from core.models.published_work import PublishWorkRequest
from pipeline.html_exporter import MAX_INLINE_IMAGE_BYTES, export_playable_theater_html
from webapp.app import create_app
from webapp.manager import WebRunManager
from webapp.models import WebRunDetail, WebRunProgress, WebRunRequest


def _make_settings(tmp_path: Path, *, with_server_key: bool = False) -> AppSettings:
    settings = AppSettings(
        work_dir=tmp_path / "data",
        input_dir=tmp_path / "data" / "input",
        output_dir=tmp_path / "data" / "output",
        sessions_dir=tmp_path / "data" / "sessions",
        lightrag_dir=tmp_path / "data" / "lightrag",
        benchmarks_dir=tmp_path / "data" / "benchmarks",
        web_dir=tmp_path / "data" / "web",
        web_uploads_dir=tmp_path / "data" / "web" / "uploads",
        web_runs_dir=tmp_path / "data" / "web" / "runs",
    )
    settings.deepseek_api_key = "sk-server-test-key" if with_server_key else None
    settings.openai_api_key = None
    settings.gemini_api_key = None
    settings.runtime_api_key = None
    settings.runtime_api_base_url = None
    settings.ensure_directories()
    return settings


def _seed_creator_run(
    manager: WebRunManager,
    *,
    run_id: str = "creator-run-1",
    session_name: str = "creator-session-1",
    with_source: bool = True,
) -> WebRunDetail:
    now = datetime.now(timezone.utc)
    input_path: str | None = None
    if with_source:
        src = manager.settings.web_uploads_dir / f"{session_name}.txt"
        src.write_text(
            "第一章 雾锁孤城\n\n夜色沉沉，林青推开旧木门，屋内灯火摇曳，桌上放着半枚铁印。",
            encoding="utf-8",
        )
        input_path = str(src)

    run = WebRunDetail(
        id=run_id,
        status="completed",
        created_at=now,
        updated_at=now,
        session_name=session_name,
        input_filename="fog_city.txt" if with_source else "",
        request=WebRunRequest(chapters=1, start_chapter=1, goal_hint="追查铁印来源"),
        progress=WebRunProgress(total_steps=4, completed_steps=4, message="运行完成"),
        input_path=input_path,
    )
    with manager._lock:
        manager._runs[run_id] = run
        manager._persist(run)
    return run


def test_builtin_sample_work_list_detail_sanitization_and_play_routes(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)

    # /play and /play/{work_id} page routes
    lobby_resp = client.get("/play")
    assert lobby_resp.status_code == 200
    assert "text/html" in lobby_resp.headers["content-type"]

    play_resp = client.get("/play/sample_novel")
    assert play_resp.status_code == 200
    assert "text/html" in play_resp.headers["content-type"]

    # Built-in honglou_dream (featured first) and sample_novel appear in reader catalog out of the box
    works_resp = client.get("/api/reader/works")
    assert works_resp.status_code == 200
    works = works_resp.json()
    assert [item["work_id"] for item in works] == ["honglou_dream", "sample_novel"]
    honglou = works[0]
    assert honglou["work_id"] == "honglou_dream"
    assert honglou["is_builtin"] is True
    assert honglou["title"] == "红楼梦·后四十回全本"
    assert honglou["cover_url"] == "/static/theater/hl-opening-manuscript.webp"
    assert honglou["total_nodes"] == 239
    assert honglou["completed_nodes"] == 239
    assert honglou["total_endings"] == 141
    assert honglou["total_clues"] >= 8
    assert honglou["play_url"] == "/play/honglou_dream"
    assert honglou["export_html_url"] == "/api/reader/works/honglou_dream/export-html"
    assert "run_id" not in honglou

    sample = works[1]
    assert sample["work_id"] == "sample_novel"
    assert sample["is_builtin"] is True
    assert sample["title"] == "雨夜追魂"
    assert sample["total_nodes"] == 16
    assert sample["completed_nodes"] == 16
    assert sample["total_endings"] == 6
    assert sample["total_clues"] >= 9
    assert sample["play_url"] == "/play/sample_novel"
    assert sample["export_html_url"] == "/api/reader/works/sample_novel/export-html"
    assert "run_id" not in sample

    # Homepage features Hongloumeng first with the upgraded cover art
    home_resp = client.get("/")
    assert home_resp.status_code == 200
    assert "/static/theater/hl-opening-manuscript.webp" in home_resp.text
    assert "/play/honglou_dream" in home_resp.text

    # Built-in Dream of the Red Chamber detail, media assets, and offline HTML export
    hl_play_resp = client.get("/play/honglou_dream")
    assert hl_play_resp.status_code == 200
    assert 'id="reader-btn-film"' in hl_play_resp.text
    assert hl_play_resp.text.index("honglou-film.js") < hl_play_resp.text.index("/static/reader.js")
    hl_detail_resp = client.get("/api/reader/works/honglou_dream")
    assert hl_detail_resp.status_code == 200
    hl_tree = hl_detail_resp.json()["tree"]
    assert hl_tree["tree_id"] == "honglou_dream"
    assert len(hl_tree["nodes"]) == 239
    assert "node_hl_ch120" in hl_tree["nodes"]
    assert hl_tree["nodes"]["node_hl_ch120"]["ending"]["tier"] == "true"
    assert len(hl_tree["nodes"]["node_hl_ch120"]["ending_variants"]) == 23
    assert len(hl_tree["fate_flags"]) == 39
    for interlude_id, expected_target, expected_flag in (
        ("node_hl_interlude_84", "node_hl_ch85", "hl_flag_saved_yingchun"),
        ("node_hl_interlude_89", "node_hl_ch90", "hl_flag_mushi_vow"),
        ("node_hl_interlude_102", "node_hl_ch103", "hl_flag_kept_handkerchief"),
        ("node_hl_interlude_105", "node_hl_ch106", "hl_flag_return_hearth"),
    ):
        interlude = hl_tree["nodes"][interlude_id]
        assert interlude["ending"] is None
        assert interlude["converges_to_node_id"] == expected_target
        assert expected_flag in interlude["grants_flags"]
        assert interlude["choices"][0]["child_node_ids"] == [expected_target]
    assert len(hl_tree["nodes"]["node_hl_ch97"]["butterfly_echoes"]) >= 1
    assert len(hl_tree["nodes"]["node_hl_ch116"]["butterfly_echoes"]) >= 4
    assert len(hl_tree["visual_bible"]["character_anchors"]) == 65
    for asset_name in (
        "scene-honglou-xiaoxiang.jpg",
        "scene-honglou-ziling.jpg",
        "scene-honglou-yihong.jpg",
        "scene-honglou-taixu.jpg",
        "scene-honglou-snow.jpg",
        "scene-honglou-furong.jpg",
        "scene-honglou-yaolu.jpg",
        "scene-honglou-ledger.jpg",
        "scene-honglou-sunhouse.jpg",
        "scene-honglou-midautumn.jpg",
        "scene-honglou-palace.jpg",
        "scene-honglou-mourning.jpg",
        "scene-honglou-raid.jpg",
        "scene-honglou-harbor.jpg",
        "scene-honglou-wedding.jpg",
        "scene-honglou-nunnery.jpg",
        "scene-honglou-ruins.jpg",
        "portrait-baoyu.jpg",
        "portrait-daiyu.jpg",
        "portrait-baochai.jpg",
        "portrait-wangxifeng.jpg",
        "portrait-tanchun.jpg",
        "portrait-yingchun.jpg",
    ):
        asset_resp = client.get(f"/api/reader/works/honglou_dream/media/{asset_name}")
        assert asset_resp.status_code == 200
        assert len(asset_resp.content) > 10000

    # Verify all 40 chapters use rich varied scenes with zero consecutive duplicate backdrops
    main_scene_urls = []
    for ch in range(81, 121):
        nid = "root" if ch == 81 else f"node_hl_ch{ch}"
        url = hl_tree["nodes"][nid]["media"]["image_url"]
        assert url
        main_scene_urls.append(url)
    assert len(set(main_scene_urls)) == 40
    for idx in range(1, len(main_scene_urls)):
        assert main_scene_urls[idx] != main_scene_urls[idx - 1], (
            f"Consecutive chapters {80 + idx} and {81 + idx} share backdrop {main_scene_urls[idx]}"
        )

    hl_export_resp = client.get("/api/reader/works/honglou_dream/export-html")
    assert hl_export_resp.status_code == 200
    assert "红楼梦·后四十回全本" in hl_export_resp.text
    assert "返青埂顽石完劫" in hl_export_resp.text
    assert "雀裘余线" in hl_export_resp.text
    assert "node_hl_tale_105_c" in hl_export_resp.text
    assert "node_hl_interlude_119" in hl_export_resp.text
    assert "data:audio/mpeg;base64," in hl_export_resp.text
    assert "data:audio/ogg;base64," in hl_export_resp.text
    assert "data:video/webm;base64," in hl_export_resp.text
    assert "hl-film-garden.webm" in hl_export_resp.text
    assert "hl-voice-hl-opening-dawn.ogg" in hl_export_resp.text
    assert "hl-south-103-1@both" in hl_export_resp.text
    assert "我去叫他来罢？" in hl_export_resp.text
    assert "data:image/webp;base64," in hl_export_resp.text
    assert "honglouAtmosphere" in hl_export_resp.text
    assert "hl-ending-book-81.webp" in hl_export_resp.text
    assert "hl-opening-dawn-tall.webp" in hl_export_resp.text
    assert "hl-opening-manuscript.webp" in hl_export_resp.text
    assert "portrait-hl-sheyue-thread.webp" in hl_export_resp.text
    assert "portrait-hl-sheyue-pose.webp" not in hl_export_resp.text

    # Sanitized work detail
    detail_resp = client.get("/api/reader/works/sample_novel")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert "run_id" not in detail
    assert detail["capabilities"] == {
        "allow_reader_branching": True,
        "server_llm_configured": False,
        "accepts_byo_runtime": True,
    }
    tree = detail["tree"]
    assert tree["tree_id"] == "sample_novel"
    assert tree["source_filename"] == ""
    assert len(tree["nodes"]) == 16
    for node in tree["nodes"].values():
        assert node["source_run_id"] == ""
        img_url = node["media"].get("image_url")
        if img_url:
            assert img_url.startswith(("/static/theater/", "/api/reader/works/sample_novel/media/"))

    # Built-in theater asset accessible through reader media endpoint
    media_resp = client.get("/api/reader/works/sample_novel/media/scene-yizhuan.jpg")
    assert media_resp.status_code == 200
    assert len(media_resp.content) > 10000

    # Unknown work returns 404
    assert client.get("/api/reader/works/does-not-exist").status_code == 404


def test_honglou_focus_download_has_its_own_scenes_and_voice_tracks(tmp_path: Path) -> None:
    client = TestClient(create_app(settings=_make_settings(tmp_path)))
    response = client.get("/play/honglou_dream?focus=1")
    assert response.status_code == 200
    assert "红楼梦·五折连映" in response.text
    assert '"tree_id":"honglou_focus"' in response.text
    assert "hl-voice-spot-hl-opening-dawn.ogg" in response.text
    assert "hl-film-silk.webm" in response.text
    assert "hl-voice-hl-cut-92-" not in response.text
    assert "data:video/webm;base64," in response.text
    assert "data:audio/ogg;base64," in response.text

    # Repeated visit uses cached focus HTML and export-html?focus=1 returns downloadable attachment
    cached_resp = client.get("/play/honglou_dream?focus=1")
    assert cached_resp.status_code == 200
    assert cached_resp.text == response.text

    export_focus = client.get("/api/reader/works/honglou_dream/export-html?focus=1")
    assert export_focus.status_code == 200
    assert "attachment" in export_focus.headers.get("content-disposition", "")
    assert "honglou-focus.html" in export_focus.headers.get("content-disposition", "")
    assert export_focus.text == response.text


def test_creator_publish_unpublish_loop_media_rewrite_and_security(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    manager = WebRunManager(settings)
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    run = _seed_creator_run(manager, run_id="run-pub-1", session_name="fog-city-session")
    other_run = _seed_creator_run(manager, run_id="run-private-2", session_name="private-session")

    # Initially unpublished
    status_before = client.get(f"/api/runs/{run.id}/publish-status")
    assert status_before.status_code == 200
    assert status_before.json() == {"published": False, "work": None}

    # Upload an image to creator's story tree (stored under /api/runs/{run_id}/media/...)
    client.get(f"/api/runs/{run.id}/story-tree")
    up_resp = client.post(
        f"/api/runs/{run.id}/story-tree/nodes/root/media/upload",
        files={"file": ("cover.png", b"\x89PNG\r\n\x1a\nfake-png-bytes", "image/png")},
    )
    assert up_resp.status_code == 200
    uploaded_name = up_resp.json()["nodes"]["root"]["media"]["image_filename"]
    assert uploaded_name

    # Also place a secret file in another unpublished run's media dir
    other_media_dir = settings.sessions_dir / other_run.session_name / "media"
    other_media_dir.mkdir(parents=True, exist_ok=True)
    (other_media_dir / "secret.png").write_bytes(b"\x89PNGsecret")

    # Also test story_media dir support on the published run
    story_media_dir = settings.sessions_dir / run.session_name / "story_media"
    story_media_dir.mkdir(parents=True, exist_ok=True)
    (story_media_dir / "extra_scene.jpg").write_bytes(b"\xff\xd8\xff\xe0extra-jpg")

    # Publish run to reader platform
    pub_resp = client.post(
        f"/api/runs/{run.id}/publish",
        json={
            "title": "雾锁孤城",
            "subtitle": "铁印悬案第一幕",
            "author_label": "墨客",
            "genre": "悬疑",
            "tags": ["悬疑", "古风"],
            "synopsis": "一枚半截铁印引出十年旧案。",
            "allow_reader_branching": True,
        },
    )
    assert pub_resp.status_code == 200
    pub_data = pub_resp.json()
    assert pub_data["published"] is True
    work_summary = pub_data["work"]
    work_id = work_summary["work_id"]
    assert work_summary["title"] == "雾锁孤城"
    assert work_summary["author_label"] == "墨客"
    assert work_summary["play_url"] == f"/play/{work_id}"
    assert "run_id" not in work_summary

    # Persisted to <runs_root>/published_works.json
    published_file = settings.web_runs_dir / "published_works.json"
    assert published_file.is_file()
    persisted = json.loads(published_file.read_text(encoding="utf-8"))
    assert any(item["work_id"] == work_id and item["run_id"] == run.id for item in persisted["works"])

    # Appears in reader catalog with builtin works pinned first
    catalog = client.get("/api/reader/works").json()
    assert [item["work_id"] for item in catalog] == ["honglou_dream", "sample_novel", work_id]

    # Detail rewrites media URL from /api/runs/... to /api/reader/works/{work_id}/media/...
    detail = client.get(f"/api/reader/works/{work_id}").json()
    root_img = detail["tree"]["nodes"]["root"]["media"]["image_url"]
    assert root_img == f"/api/reader/works/{work_id}/media/{uploaded_name}"
    assert run.id not in json.dumps(detail, ensure_ascii=False)

    # Media endpoint serves both media/ and story_media/ files of the published work
    assert client.get(root_img).status_code == 200
    assert client.get(f"/api/reader/works/{work_id}/media/extra_scene.jpg").status_code == 200

    # Security: path traversal & cross-run access strictly blocked
    assert client.get(f"/api/reader/works/{work_id}/media/..%2Fstory_tree.json").status_code in {400, 404}
    assert client.get(f"/api/reader/works/{work_id}/media/..%5C..%5Cpublished_works.json").status_code in {400, 404}
    assert client.get(f"/api/reader/works/{work_id}/media/secret.png").status_code == 404

    # Republishing updates metadata and preserves work_id
    repub = client.post(
        f"/api/runs/{run.id}/publish",
        json={"title": "雾锁孤城·修订版", "allow_reader_branching": False},
    )
    assert repub.status_code == 200
    assert repub.json()["work"]["work_id"] == work_id
    assert repub.json()["work"]["title"] == "雾锁孤城·修订版"
    assert repub.json()["work"]["allow_reader_branching"] is False

    # Publish status reflects published=True
    status_after = client.get(f"/api/runs/{run.id}/publish-status").json()
    assert status_after["published"] is True
    assert status_after["work"]["work_id"] == work_id

    # Unpublish removes work from reader catalog
    unpub = client.post(f"/api/runs/{run.id}/unpublish")
    assert unpub.status_code == 200
    assert unpub.json() == {"published": False, "work": None}
    assert client.get(f"/api/reader/works/{work_id}").status_code == 404
    assert [item["work_id"] for item in client.get("/api/reader/works").json()] == [
        "honglou_dream",
        "sample_novel",
    ]


def test_publish_empty_run_without_tree_or_text_raises_400(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    manager = WebRunManager(settings)
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    empty_run = _seed_creator_run(
        manager,
        run_id="empty-run",
        session_name="empty-session",
        with_source=False,
    )

    with pytest.raises(ValueError):
        manager.publish_run_to_reader(empty_run.id, PublishWorkRequest(title="空任务"))

    resp = client.post(f"/api/runs/{empty_run.id}/publish", json={"title": "空任务"})
    assert resp.status_code == 400


def test_reader_explore_prebuilt_403_422_and_byo_llm_without_persisting_keys(
    tmp_path: Path,
    monkeypatch,
) -> None:
    settings = _make_settings(tmp_path, with_server_key=False)
    manager = WebRunManager(settings)
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    # 1. Prebuilt branch on sample_novel succeeds with zero key & zero LLM calls
    prebuilt_resp = client.post(
        "/api/reader/works/sample_novel/explore",
        json={"node_id": "root", "choice_id": "branch_tail_captain"},
    )
    assert prebuilt_resp.status_code == 200
    prebuilt = prebuilt_resp.json()
    assert prebuilt["generated_by"] == "prebuilt"
    assert prebuilt["new_node_id"] == "node_ch3_tail"
    assert prebuilt["work"]["tree"]["active_node_id"] == "node_ch3_tail"

    # 2. Custom free-action on sample_novel without server key or BYO override returns 422
    no_key_resp = client.post(
        "/api/reader/works/sample_novel/explore",
        json={"node_id": "root", "action_text": "先放火烧掉义庄偏房，逼暗处之人现身。"},
    )
    assert no_key_resp.status_code == 422
    assert "API" in no_key_resp.json()["detail"]

    # 3. Published work with allow_reader_branching=False returns 403 for unbuilt exploration
    run = _seed_creator_run(manager, run_id="locked-run", session_name="locked-session")
    pub = client.post(
        f"/api/runs/{run.id}/publish",
        json={"title": "锁定分支作品", "allow_reader_branching": False},
    ).json()
    locked_work_id = pub["work"]["work_id"]
    forbidden_resp = client.post(
        f"/api/reader/works/{locked_work_id}/explore",
        json={"node_id": "root", "action_text": "强行改写剧情走向"},
    )
    assert forbidden_resp.status_code == 403

    # 4. BYO runtime override generates new branch on sample_novel and persists cleanly to reader_sessions
    byo_secret = "sk-byo-reader-secret-never-save-999"

    async def fake_complete_text(self, **kwargs):
        assert self.settings.runtime_api_key == byo_secret
        return LLMTextResponse(
            text="第三章 火照义庄\n\n沈照反手打翻油灯，火舌顺着干草卷起，檐下黑影果然按捺不住现了身。"
        )

    monkeypatch.setattr("core.llm.litellm_client.LiteLLMService.complete_text", fake_complete_text)

    byo_resp = client.post(
        "/api/reader/works/sample_novel/explore",
        json={
            "node_id": "root",
            "action_text": "反手打翻油灯，借火光逼出檐下黑影。",
            "tone": "破局险招",
            "runtime_api_override": {
                "api_base_url": "https://api.example.invalid/v1",
                "api_key": byo_secret,
                "wire_api": "chat",
            },
        },
    )
    assert byo_resp.status_code == 200
    byo_data = byo_resp.json()
    assert byo_data["generated_by"] == "byo_llm"
    new_node_id = byo_data["new_node_id"]
    assert new_node_id in byo_data["work"]["tree"]["nodes"]
    assert "火照义庄" in byo_data["work"]["tree"]["nodes"][new_node_id]["text"]

    # Saved to <web_dir>/reader_sessions/sample_novel_tree.json and NEVER leaks BYO API key anywhere
    session_tree_path = settings.web_dir / "reader_sessions" / "sample_novel_tree.json"
    assert session_tree_path.is_file()
    raw_tree = session_tree_path.read_text(encoding="utf-8")
    assert new_node_id in raw_tree
    assert byo_secret not in raw_tree
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert byo_secret not in path.read_text(encoding="utf-8", errors="ignore")


def test_offline_single_file_html_export_inlines_assets_and_escapes_script_tags(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    manager = WebRunManager(settings)
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    # Export builtin sample_novel via HTTP API
    export_resp = client.get("/api/reader/works/sample_novel/export-html")
    assert export_resp.status_code == 200
    assert "text/html" in export_resp.headers["content-type"]
    assert "attachment;" in export_resp.headers["content-disposition"]
    html_text = export_resp.text

    # Zero external dependencies
    assert "fonts.googleapis.com" not in html_text
    assert "https://cdn" not in html_text
    # Dark cinema aesthetic & interactive engine markers
    assert "#05070b" in html_text
    assert "#dda872" in html_text
    assert "localStorage" in html_text
    assert "AudioContext" in html_text
    assert "required_clue_ids" in html_text
    assert "ending-curtain" in html_text
    # Built-in images are inlined as base64 Data URIs
    assert "data:image/jpeg;base64," in html_text
    assert "hl-voice-hl-opening-dawn.ogg" not in html_text
    assert "data:video/webm;base64," not in html_text

    # Test XSS / </script> escaping + >1.2MB image skip safety
    detail = manager.get_reader_work("sample_novel")
    evil_payload = "</script><script>alert('xss')</script>"
    detail.title = f"雨夜追魂 {evil_payload}"
    detail.tree.nodes["root"].text = f"第一章 试探\n\n他说：{evil_payload}"

    big_img = tmp_path / "huge.png"
    big_img.write_bytes(b"\x89PNG" + b"0" * (MAX_INLINE_IMAGE_BYTES + 1024))
    detail.tree.nodes["root"].media.image_url = "/api/reader/works/sample_novel/media/huge.png"

    static_dir = Path(__file__).resolve().parent.parent / "webapp" / "static"
    exported_evil = export_playable_theater_html(
        detail,
        static_dir=static_dir,
        media_resolver=lambda name: big_img if name == "huge.png" else None,
    )
    # Must NEVER contain unescaped closing script injection
    assert "</script><script>alert('xss')" not in exported_evil
    assert "\\u003c/script\\u003e" in exported_evil
    # Huge >1.2MB image must be skipped instead of bloating HTML
    assert "data:image/png;base64," not in exported_evil


def test_creator_work_server_llm_explore_and_fake_manager_fallback(
    tmp_path: Path,
    monkeypatch,
) -> None:
    settings = _make_settings(tmp_path, with_server_key=True)
    manager = WebRunManager(settings)
    app = create_app(settings=settings, run_manager=manager)
    client = TestClient(app)

    run = _seed_creator_run(manager, run_id="srv-run-1", session_name="srv-session-1")
    pub = client.post(
        f"/api/runs/{run.id}/publish",
        json={"title": "服务端探索测试", "allow_reader_branching": True},
    ).json()
    work_id = pub["work"]["work_id"]

    detail = client.get(f"/api/reader/works/{work_id}").json()
    assert detail["capabilities"]["server_llm_configured"] is True
    first_choice_id = detail["tree"]["nodes"]["root"]["choices"][0]["id"]

    async def fake_complete_text(self, **kwargs):
        return LLMTextResponse(
            text="第二章 暗巷铁印\n\n林青顺着灯影摸到后巷，铁印背面的缺口恰好卡进了石碑暗槽。"
        )

    monkeypatch.setattr("core.llm.litellm_client.LiteLLMService.complete_text", fake_complete_text)

    explore_resp = client.post(
        f"/api/reader/works/{work_id}/explore",
        json={"node_id": "root", "choice_id": first_choice_id},
    )
    assert explore_resp.status_code == 200
    payload = explore_resp.json()
    assert payload["generated_by"] == "server_llm"
    new_node_id = payload["new_node_id"]
    assert "暗巷铁印" in payload["work"]["tree"]["nodes"][new_node_id]["text"]

    # Re-visiting the same choice now returns prebuilt without calling LLM again
    def fail_if_called(self, **kwargs):
        raise AssertionError("prebuilt branch must not invoke LLM")

    monkeypatch.setattr("core.llm.litellm_client.LiteLLMService.complete_text", fail_if_called)
    revisit = client.post(
        f"/api/reader/works/{work_id}/explore",
        json={"node_id": "root", "choice_id": first_choice_id},
    )
    assert revisit.status_code == 200
    assert revisit.json()["generated_by"] == "prebuilt"
    assert revisit.json()["new_node_id"] == new_node_id

    # Minimal FakeRunManager without reader methods still works gracefully
    class MinimalFakeManager:
        pass

    fallback_app = create_app(settings=_make_settings(tmp_path / "fallback"), run_manager=MinimalFakeManager())  # type: ignore[arg-type]
    fb_client = TestClient(fallback_app)
    assert fb_client.get("/api/reader/works").status_code == 200
    assert fb_client.get("/api/runs/any/publish-status").json() == {"published": False, "work": None}


def test_docker_web_deploy_excludes_pyside6_and_lazy_loads_heavy_stack() -> None:
    import subprocess
    import sys
    import tomllib

    repo_root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    core_deps = [d.lower() for d in pyproject["project"]["dependencies"]]
    desktop_deps = [d.lower() for d in pyproject["project"]["optional-dependencies"]["desktop"]]
    assert not any(d.startswith("pyside6") for d in core_deps)
    assert any(d.startswith("pyside6") for d in desktop_deps)

    build_script = (repo_root / "scripts" / "build_standalone.py").read_text(encoding="utf-8")
    assert ".[desktop]" in build_script

    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from webapp.app import create_app; create_app(); "
                "loaded = [m for m in ('litellm','lightrag','deepeval','langgraph','PySide6','orchestrator') if m in sys.modules]; "
                "assert not loaded, f'Heavy modules eagerly loaded: {loaded}'"
            ),
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert probe.returncode == 0, probe.stderr or probe.stdout


