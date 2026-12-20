from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from config.settings import AppSettings
from orchestrator import ChapterRunResult, PipelineRunResult
from pipeline.stage1_extraction.novel_indexer import IndexingResult
from webapp.app import create_app


def _make_settings(tmp_path: Path) -> AppSettings:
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
    settings.openai_api_key = None
    settings.gemini_api_key = None
    settings.media.image_provider = "auto"
    settings.media.video_provider = "auto"
    settings.ensure_directories()
    return settings


def test_sample_preview_opens_interactive_story_tree_with_media_and_export(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)

    # /studio/theater route serves studio HTML cleanly
    page_resp = client.get("/studio/theater")
    assert page_resp.status_code == 200
    assert "story-theater.js" in page_resp.text
    assert 'id="theater"' in page_resp.text

    # Bookshelf lists built-in playable sample even before any run exists
    shelf_before = client.get("/api/theater/bookshelf")
    assert shelf_before.status_code == 200
    assert shelf_before.json()[0]["is_builtin_sample"] is True
    assert shelf_before.json()[0]["unlocked_endings"] == 4

    # Open built-in sample preview without any API key
    preview_resp = client.post("/api/examples/sample_novel/preview-run")
    assert preview_resp.status_code == 201
    run_id = preview_resp.json()["id"]

    tree_resp = client.get(f"/api/runs/{run_id}/story-tree")
    assert tree_resp.status_code == 200
    tree = tree_resp.json()
    assert tree["work_title"] == "雨夜追魂"
    assert tree["active_node_id"] == "node_ch3_warehouse"
    assert "node_ch3_tail" in tree["nodes"]
    assert "node_ch4_true_end" in tree["nodes"]
    assert tree["nodes"]["node_ch4_true_end"]["ending"]["tier"] == "true"

    # Inline edit node text
    edit_resp = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/node_ch3_tail/edit-text",
        json={"text": "第三章 黑线捕头\n\n雨声更密，沈照按住袖中铜扣。", "title": "黑线捕头·修订"},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["nodes"]["node_ch3_tail"]["title"] == "黑线捕头·修订"

    # Built-in Nano Banana cinematic art asset is attached and servable
    image_url = tree["nodes"]["node_ch3_warehouse"]["media"]["image_url"]
    assert image_url == "/static/theater/scene-warehouse.jpg"
    media_resp = client.get(image_url)
    assert media_resp.status_code == 200
    assert len(media_resp.content) > 10000
    assert len(tree["nodes"]["node_ch3_warehouse"]["beats"]) == 2
    assert tree["visual_bible"]["character_anchors"][0]["portrait_url"] == "/static/theater/portrait-shenzhao.jpg"

    # Path traversal is blocked
    bad_media = client.get(f"/api/runs/{run_id}/media/..%2Fstory_tree.json")
    assert bad_media.status_code in {400, 404}

    # S/L switch to parallel branch & export active path
    activate_resp = client.post(
        f"/api/runs/{run_id}/story-tree/activate",
        json={"node_id": "node_ch3_tail"},
    )
    assert activate_resp.status_code == 200
    assert activate_resp.json()["active_node_id"] == "node_ch3_tail"

    export_resp = client.get(f"/api/runs/{run_id}/story-tree/export")
    assert export_resp.status_code == 200
    exported = export_resp.json()
    assert exported["active_node_id"] == "node_ch3_tail"
    assert exported["chapter_count"] == 2
    assert "第一章 雨夜追魂" in exported["text_content"]
    assert "黑线捕头" in exported["text_content"]


def test_story_tree_choices_visual_bible_and_choice_card_media(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)
    run_id = client.post("/api/examples/sample_novel/preview-run").json()["id"]

    # Update VisualBible
    vb_resp = client.post(
        f"/api/runs/{run_id}/story-tree/visual-bible",
        json={
            "art_style": "水墨暗金电影概念图",
            "palette": "玄黑与暖铜",
            "lighting": "残灯侧逆光",
            "camera_language": "16:9 宽银幕",
            "negative_prompt": "水印",
            "character_anchors": [
                {"name": "沈照", "appearance": "清瘦警觉", "costume": "深青短氅", "color_accent": "铜金"}
            ],
        },
    )
    assert vb_resp.status_code == 200
    assert vb_resp.json()["visual_bible"]["art_style"] == "水墨暗金电影概念图"

    # Generate new 3 choices on active node (rule fallback without LLM key)
    choices_resp = client.post(
        f"/api/runs/{run_id}/story-tree/choices",
        json={"parent_node_id": "node_ch3_warehouse", "goal_hint": "追查南渡口青色火光"},
    )
    assert choices_resp.status_code == 200
    choices = choices_resp.json()["nodes"]["node_ch3_warehouse"]["choices"]
    assert len(choices) == 3

    # Generate preview image for a specific choice card
    choice_id = choices[0]["id"]
    img_resp = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/node_ch3_warehouse/media",
        json={"kind": "image", "choice_id": choice_id},
    )
    assert img_resp.status_code == 200
    updated_choice = next(
        item
        for item in img_resp.json()["nodes"]["node_ch3_warehouse"]["choices"]
        if item["id"] == choice_id
    )
    assert updated_choice["preview_image_url"]

    # Video without endpoint returns clear 422 guidance
    vid_resp = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/node_ch3_warehouse/media",
        json={"kind": "video"},
    )
    assert vid_resp.status_code == 422
    assert "尚未配置视频模型凭据" in vid_resp.json()["detail"]

    # Director storyboard pack exports tailored prompts for LibTV, Metaso & Google Flow
    pack_resp = client.get(f"/api/runs/{run_id}/story-tree/nodes/node_ch3_warehouse/storyboard-pack")
    assert pack_resp.status_code == 200
    pack = pack_resp.json()
    assert [card["platform_id"] for card in pack["cards"]] == ["libtv", "metaso", "gemini_flow"]

    # Manual upload (drag & drop workflow for Flow / LibTV / Metaso web exports)
    up_mp4 = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/node_ch3_warehouse/media/upload",
        files={"file": ("flow_clip.mp4", b"\x00\x00\x00\x18ftypmp42demo", "video/mp4")},
    )
    assert up_mp4.status_code == 200
    uploaded_node = up_mp4.json()["nodes"]["node_ch3_warehouse"]
    assert uploaded_node["media"]["video_provider"] == "manual_upload"
    assert uploaded_node["media"]["has_audio"] is True
    assert client.get(uploaded_node["media"]["video_url"]).status_code == 200

    # Auto-split beats & upload character lock portrait
    beats_resp = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/node_ch3_tail/beats",
        json={"beat_count": 3},
    )
    assert beats_resp.status_code == 200
    assert len(beats_resp.json()["nodes"]["node_ch3_tail"]["beats"]) == 3

    portrait_resp = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/node_ch3_warehouse/media/upload",
        data={"character_name": "沈照"},
        files={"file": ("shenzhao.jpg", b"\xff\xd8\xff\xe0demojpg", "image/jpeg")},
    )
    assert portrait_resp.status_code == 200
    anchor = portrait_resp.json()["visual_bible"]["character_anchors"][0]
    assert anchor["portrait_url"].startswith(f"/api/runs/{run_id}/media/")


def test_story_tree_multi_candidate_branch_execution_completes_asynchronously(
    tmp_path: Path,
    monkeypatch,
) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)
    run_id = client.post("/api/examples/sample_novel/preview-run").json()["id"]

    counter = {"n": 0}

    async def fake_run_revival_generation(self, **kwargs):
        counter["n"] += 1
        session_name = kwargs["session_name"]
        start_chapter = kwargs["start_chapter"]
        out_dir = self.settings.output_dir / session_name
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"chapter_{start_chapter}.md"
        out_file.write_text(
            f"第{start_chapter}章 候选分支{counter['n']}\n\n雾起南渡口，沈照盯着岸边青光，手按细刃缓步上前。",
            encoding="utf-8",
        )
        now = datetime.now(timezone.utc)
        return PipelineRunResult(
            session_name=session_name,
            input_path=str(kwargs["input_path"]),
            stage1_snapshot_path=str(out_dir / "stage1.json"),
            index_result=IndexingResult(
                source_path=str(kwargs["input_path"]),
                chunk_count=1,
                character_count=100,
            ),
            started_at=now,
            finished_at=now,
            status="completed",
            chapters=[
                ChapterRunResult(
                    chapter_number=start_chapter,
                    skeleton_path=str(out_dir / f"skeleton_{start_chapter}.json"),
                    status="completed",
                    output_path=str(out_file),
                )
            ],
        )

    monkeypatch.setattr("webapp.manager.TaiJianOrchestrator.run_revival_generation", fake_run_revival_generation)

    tree = client.get(f"/api/runs/{run_id}/story-tree").json()
    choice_ids = [item["id"] for item in tree["nodes"]["node_ch3_warehouse"]["choices"][:2]]

    branch_resp = client.post(
        f"/api/runs/{run_id}/story-tree/branch",
        json={
            "parent_node_id": "node_ch3_warehouse",
            "choice_ids": choice_ids,
            "user_note": "强调雾气与火光颜色",
            "auto_generate_image": True,
        },
    )
    assert branch_resp.status_code == 200
    created_ids = [
        node["node_id"]
        for node in branch_resp.json()["nodes"].values()
        if node["parent_id"] == "node_ch3_warehouse" and node["status"] == "generating"
    ]
    assert len(created_ids) == 2

    # Also test custom free-action ("4th choice") branching
    free_resp = client.post(
        f"/api/runs/{run_id}/story-tree/free-action",
        json={
            "parent_node_id": "node_ch3_gate",
            "action_text": "故意将假黑玉抛进江心，诱使暗青锦现身。",
            "auto_generate_image": True,
        },
    )
    assert free_resp.status_code == 200
    free_created = [
        node["node_id"]
        for node in free_resp.json()["nodes"].values()
        if node["parent_id"] == "node_ch3_gate" and node["status"] == "generating"
    ]
    assert len(free_created) == 1
    created_ids.extend(free_created)

    # Poll until both parallel candidate nodes and their auto-generated images finish
    final_tree = None
    for _ in range(40):
        final_tree = client.get(f"/api/runs/{run_id}/story-tree").json()
        done = all(
            final_tree["nodes"][nid]["status"] != "generating"
            and final_tree["nodes"][nid]["media"]["image_status"] != "generating"
            for nid in created_ids
        )
        if done:
            break
        time.sleep(0.1)

    assert final_tree is not None
    for nid in created_ids:
        node = final_tree["nodes"][nid]
        assert node["status"] == "completed"
        assert "雾起南渡口" in node["text"]
        assert node["media"]["image_url"]
        assert len(node["choices"]) == 3


def test_unified_workbench_theater_run_and_mode_switcher(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)

    # Studio page exposes unified mode switcher and 3-mode start picker
    studio_html = client.get("/studio/start").text
    assert 'class="studio-mode-switcher"' in studio_html
    assert 'class="creation-mode-picker"' in studio_html
    assert 'value="auto"' in studio_html
    assert 'value="revival"' in studio_html
    assert 'value="theater"' in studio_html
    assert 'id="theater-toggle-sidebar"' in studio_html
    assert 'id="branch-from-review-button"' in studio_html

    # Instant theater run creation shares the exact same run_id in /api/runs and /story-tree
    manuscript = "第一章 雪夜孤灯\n\n周远推开茶寮木门，门楣上悬着的铜铃只响了一声。".encode("utf-8")
    create_resp = client.post(
        "/api/theater/runs",
        files={"file": ("snow_night.txt", manuscript, "text/plain")},
        data={"start_chapter": "2", "goal_hint": "追查茶寮后院的脚步声"},
    )
    assert create_resp.status_code == 201, create_resp.text
    summary = create_resp.json()
    run_id = summary["id"]
    assert summary["status"] == "completed"

    # Visible in unified run list & detail
    run_detail = client.get(f"/api/runs/{run_id}")
    assert run_detail.status_code == 200
    assert run_detail.json()["input_filename"] == "snow_night.txt"

    # StoryTree is immediately initialized with choices ready for branching
    tree_resp = client.get(f"/api/runs/{run_id}/story-tree")
    assert tree_resp.status_code == 200
    tree = tree_resp.json()
    root_id = tree["root_node_id"]
    assert root_id in tree["nodes"]
    assert len(tree["nodes"][root_id]["choices"]) == 3


def test_creator_immersive_writer_flow_backtrack_and_manuscript_export(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)

    # Studio HTML exposes creator immersive flow-writing workspace and controls
    html = client.get("/studio/theater").text
    assert 'id="theater-writer-flow"' in html
    assert 'id="theater-view-writer"' in html
    assert 'id="workbench-flow-write-button"' in html
    assert 'id="writer-export-md"' in html
    assert 'id="writer-send-manuscript"' in html

    run_id = client.post("/api/examples/sample_novel/preview-run").json()["id"]

    # Walk down Branch A: root -> node_ch3_warehouse -> node_ch4_gu_mansion -> node_ch5_ferry_siege
    client.post(f"/api/runs/{run_id}/story-tree/activate", json={"node_id": "node_ch5_ferry_siege"})
    exp_a = client.get(f"/api/runs/{run_id}/story-tree/export?format=md").json()
    assert exp_a["format"] == "md"
    assert exp_a["chapter_count"] == 4
    assert exp_a["total_chars"] > 4500
    assert "# 《雨夜追魂》" in exp_a["text_content"]
    assert "夜探顾府账房" in exp_a["text_content"]
    assert "血战顾家船坞" in exp_a["text_content"]

    # Backtrack to earlier decision point (root) and switch to Branch B: node_ch3_gate -> node_ch4_teahouse_duel
    client.post(f"/api/runs/{run_id}/story-tree/activate", json={"node_id": "root"})
    client.post(f"/api/runs/{run_id}/story-tree/activate", json={"node_id": "node_ch4_teahouse_duel"})
    exp_b = client.get(f"/api/runs/{run_id}/story-tree/export?format=txt").json()
    assert exp_b["format"] == "txt"
    assert exp_b["chapter_count"] == 3
    assert "当街亮扣" in exp_b["text_content"]
    assert "醉墨楼截暗线" in exp_b["text_content"]
    assert "夜探顾府账房" not in exp_b["text_content"]
    # Old timeline remains preserved in the tree
    tree = client.get(f"/api/runs/{run_id}/story-tree").json()
    assert "node_ch4_gu_mansion" in tree["nodes"]
    assert "node_ch5_ferry_siege" in tree["nodes"]


def test_builtin_honglou_dream_studio_bookshelf_preview_and_manuscript_export(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path))
    client = TestClient(app)

    shelf = client.get("/api/theater/bookshelf").json()
    assert [item["example_id"] for item in shelf[:2]] == ["sample_novel", "honglou_dream"]
    assert shelf[1]["is_builtin_sample"] is True
    assert shelf[1]["unlocked_endings"] == 141

    preview = client.post("/api/examples/honglou_dream/preview-run")
    assert preview.status_code == 201
    run_id = preview.json()["id"]
    assert run_id == "example-preview-honglou_dream"

    tree = client.get(f"/api/runs/{run_id}/story-tree").json()
    assert tree["work_title"] == "红楼梦·后四十回全本"
    assert len(tree["nodes"]) == 239
    assert tree["nodes"]["node_hl_ch120"]["ending"]["tier"] == "true"

    first = tree["nodes"]["root"]["beats"][0]
    assert first["media"]["vertical_image_url"].endswith("hl-opening-dawn-tall.webp")
    replaced = client.post(
        f"/api/runs/{run_id}/story-tree/nodes/root/media/upload",
        data={"beat_id": first["beat_id"]},
        files={"file": ("opening.jpg", b"\xff\xd8\xff\xe0demojpg", "image/jpeg")},
    )
    assert replaced.status_code == 200
    assert replaced.json()["nodes"]["root"]["beats"][0]["media"]["vertical_image_url"] is None

    # A director can replace the shot being viewed without changing the original chapter.
    ch103 = tree["nodes"]["node_hl_ch103"]
    flag = "hl_flag_kept_handkerchief"
    version = next(v for v in ch103["editions"] if v["required_flags"] == [flag])
    base_url = f"/api/runs/{run_id}/story-tree/nodes/node_hl_ch103"
    uploaded = client.post(
        f"{base_url}/media/upload",
        data={"beat_id": version["beats"][0]["beat_id"], "edition_flags": flag},
        files={"file": ("south.jpg", b"\xff\xd8\xff\xe0demojpg", "image/jpeg")},
    )
    assert uploaded.status_code == 200
    changed = uploaded.json()["nodes"]["node_hl_ch103"]
    edition = next(v for v in changed["editions"] if v["required_flags"] == [flag])
    assert edition["beats"][0]["media"]["source_mode"] == "manual_upload"
    assert edition["beats"][0]["media"]["vertical_image_url"] is None
    assert changed["beats"] == ch103["beats"]
    recut = client.post(f"{base_url}/beats", json={"beat_count": 3, "edition_flags": [flag]})
    assert recut.status_code == 200
    edited = recut.json()["nodes"]["node_hl_ch103"]
    assert len(next(v for v in edited["editions"] if v["required_flags"] == [flag])["beats"]) == 3
    assert edited["beats"] == ch103["beats"]

    # Walk to Chapter 120 full canon spine & export compiled 40-chapter manuscript (~286k chars)
    client.post(f"/api/runs/{run_id}/story-tree/activate", json={"node_id": "node_hl_ch120"})
    exp = client.get(f"/api/runs/{run_id}/story-tree/export?format=md").json()
    assert exp["chapter_count"] == 40
    assert exp["total_chars"] > 280000
    assert "悼芙蓉痴情再病" in exp["text_content"]
    assert "返青埂顽石完劫" in exp["text_content"]
    selected = client.get(
        f"/api/runs/{run_id}/story-tree/export",
        params={"format": "md", "flags": "hl_flag_kept_handkerchief,hl_flag_return_hearth"},
    ).json()
    assert selected["chapter_count"] == 42
    assert "送回" in selected["text_content"]
    assert "惜残灯病姝惊夜永" in selected["text_content"]
    assert "染楼" in selected["text_content"] and "董四娘" in selected["text_content"]
    assert "二爷迟了" not in selected["text_content"]
    assert "行薄礼白屋成婚" not in selected["text_content"]
    assert "二爷迟了" in exp["text_content"]

    # Also test Butterfly-Effect convergence interlude off Chapter 89 (grants fate flag & rejoins Ch 90)
    assert len(tree["fate_flags"]) == 39
    assert len(tree["nodes"]["node_hl_ch120"]["ending_variants"]) == 23
    interlude = tree["nodes"]["node_hl_interlude_89"]
    assert interlude["ending"] is None
    assert interlude["converges_to_node_id"] == "node_hl_ch90"
    assert "hl_flag_mushi_vow" in interlude["grants_flags"]
    client.post(f"/api/runs/{run_id}/story-tree/activate", json={"node_id": "node_hl_interlude_89"})
    exp_alt = client.get(f"/api/runs/{run_id}/story-tree/export?format=txt").json()
    assert exp_alt["chapter_count"] == 10
    assert "潇湘夜誓明木石" in exp_alt["text_content"]

    client.post(f"/api/runs/{run_id}/story-tree/activate", json={"node_id": "node_hl_tale_89_c"})
    branch = client.get(f"/api/runs/{run_id}/story-tree/export?format=md").json()
    assert branch["chapter_count"] == 13
    assert tree["nodes"]["node_hl_tale_89_c"]["title"] in branch["text_content"]
    assert tree["nodes"]["node_hl_tale_89_b"]["title"] not in branch["text_content"]
