from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from core.models.revival import (
    CharacterVoiceRule,
    DirectorArcOption,
    DirectorArcOptions,
    RevivalTrustReport,
    SelectedArc,
    WorkSkill,
)
from core.models.story_tree import CharacterVisualAnchor, VisualBible
from pipeline.story_tree import StoryTreeService, StoryTreeStore


def _sample_work_skill() -> WorkSkill:
    return WorkSkill(
        source_digest="abc",
        generated_at=datetime.now(timezone.utc),
        work_title="雨夜追魂",
        voice_rules=["第三人称限知视角", "短句克制"],
        rhythm_rules=["对话与动作交替"],
        character_voice_map=[
            CharacterVoiceRule(character_name="沈照", voice_summary="沉静克制，言简意赅"),
            CharacterVoiceRule(character_name="苏晚", voice_summary="清冷果断，点到即止"),
        ],
        world_rules=["青石城禁私藏军械"],
        open_threads=["黑玉另一半去向", "南渡口火光暗号"],
        forbidden_moves=["禁止现代心理学术语"],
    )


def test_story_tree_initializes_from_revival_outputs_and_exports_active_path(tmp_path: Path) -> None:
    service = StoryTreeService()
    arc_options = DirectorArcOptions(
        generated_at=datetime.now(timezone.utc),
        options=[
            DirectorArcOption(
                id="arc_a",
                title="追查账册",
                character_focus=["沈照"],
                emotional_direction="冷静查证",
                must_happen=["在旧货栈核对账页"],
            ),
            DirectorArcOption(
                id="arc_b",
                title="试探苏晚",
                character_focus=["沈照", "苏晚"],
                emotional_direction="机锋相对",
                must_happen=["当面追问黑旗营旧事"],
            ),
            DirectorArcOption(
                id="arc_c",
                title="硬闯渡口",
                character_focus=["沈照"],
                emotional_direction="破釜沉舟",
                must_happen=["孤身提前赴约"],
            ),
        ],
    )
    selected_arc = SelectedArc(
        selected_option_id="arc_a",
        selected_at=datetime.now(timezone.utc),
        arc_options_digest="digest1",
    )
    trust_report = RevivalTrustReport(
        status="pass",
        summary="通过",
        generated_at=datetime.now(timezone.utc),
        chapter_number=3,
    )
    source = "第一章 雨夜\n青石城下雨了。\n\n第二章 旧友\n顾行舟推门进来。"
    chapter3 = "雨停了。沈照翻开旧账册，发现夹页里藏着一枚残印。"

    tree = service.build_initial_tree(
        tree_id="run-1",
        work_title="雨夜追魂",
        source_filename="雨夜追魂.txt",
        source_text=source,
        work_skill=_sample_work_skill(),
        arc_options=arc_options,
        selected_arc=selected_arc,
        latest_chapter_number=3,
        latest_chapter_text=chapter3,
        trust_report=trust_report,
        quality_summary="对话自然",
        source_run_id="run-1",
    )

    assert tree.root_node_id == "root"
    assert tree.active_node_id == "node_ch3_1"
    assert tree.nodes["root"].chapter_number == 2
    assert len(tree.nodes["root"].choices) == 3
    assert tree.nodes["root"].choices[0].child_node_ids == ["node_ch3_1"]
    assert len(tree.nodes["node_ch3_1"].choices) == 3
    assert len(tree.visual_bible.character_anchors) == 2

    exported = tree.export_active_path_text()
    assert "第一章 雨夜" in exported
    assert "第3章 追查账册" in exported
    assert chapter3 in exported

    store = StoryTreeStore()
    store.save(tmp_path, tree)
    reloaded = store.load(tmp_path)
    assert reloaded is not None
    assert reloaded.active_node_id == "node_ch3_1"
    assert reloaded.export_active_path_text() == exported


def test_story_tree_supports_multi_candidate_branching_and_save_load_switch() -> None:
    service = StoryTreeService()
    tree = service.build_sample_interactive_tree(
        tree_id="sample",
        source_filename="sample_novel.txt",
        source_text="第一章 雨夜\n义庄灯火未灭。\n\n第二章 旧友\n捕头踹开了铺门。",
        showcase_excerpt="第三章 旧货栈\n沈照推门进去，苏晚坐在桌边。",
        evaluation_summary="节奏稳定",
        source_run_id="example-preview-sample",
    )

    assert len(tree.nodes) == 16
    assert tree.active_node_id == "node_ch3_warehouse"
    assert len(tree.siblings_of("node_ch3_warehouse")) == 3
    stats = tree.exploration_stats()
    assert stats["unlocked_endings"] == 6
    assert stats["active_clues"] >= 4
    assert "node_ch6_grand_truth" in tree.nodes
    assert tree.nodes["node_ch6_grand_truth"].ending is not None
    assert tree.nodes["node_ch6_grand_truth"].ending.tier == "true"
    assert tree.nodes["node_ch4_true_end"].ending is not None
    assert tree.nodes["node_ch4_true_end"].ending.tier == "true"

    # Switch (S/L) to parallel branch
    service.activate_node(tree, "node_ch3_tail")
    assert tree.active_node_id == "node_ch3_tail"
    assert "黑线捕头" in tree.export_active_path_text()
    assert "旧货栈" not in tree.export_active_path_text()
    assert any(c.clue_id == "clue_green_fire_code" for c in tree.nodes["node_ch3_tail"].clues)

    # Free action custom choice + inline text edit
    free_choice = service.add_free_action_choice(
        tree=tree,
        parent_node_id="node_ch3_tail",
        action_text="趁夜色在茶寮外留一枚假铜扣，引蛇出洞。",
    )
    assert free_choice.is_custom_action is True
    assert free_choice in tree.nodes["node_ch3_tail"].choices
    service.update_node_text(
        tree=tree,
        node_id="node_ch3_tail",
        new_text="第三章 黑线捕头\n\n沈照捏紧铜扣，听清了茶寮里的每一句话。",
    )
    assert "听清了茶寮里的每一句话" in tree.nodes["node_ch3_tail"].text

    # Generate two candidate variants under the same parent choice
    root = tree.nodes["root"]
    third_choice = root.choices[2]
    node_v1 = service.create_pending_branch_node(tree=tree, parent_node_id="root", choice=third_choice)
    node_v2 = service.create_pending_branch_node(tree=tree, parent_node_id="root", choice=third_choice)
    assert node_v1.variant_index == 2
    assert node_v2.variant_index == 3
    assert node_v1.node_id in third_choice.child_node_ids
    assert node_v2.node_id in third_choice.child_node_ids

    service.complete_branch_node(
        tree=tree,
        node_id=node_v1.node_id,
        text="第三章 当街亮扣\n沈照将铜扣按在柜面上，满街骤静。",
        trust_status="pass",
    )
    service.fail_branch_node(
        tree=tree,
        node_id=node_v2.node_id,
        error_message="模型超时",
    )
    assert tree.active_node_id == node_v1.node_id
    assert tree.nodes[node_v2.node_id].status == "failed"
    assert tree.nodes[node_v2.node_id].error_message == "模型超时"


@pytest.mark.asyncio
async def test_story_tree_generates_fallback_choices_without_llm() -> None:
    service = StoryTreeService()
    tree = service.build_initial_tree(
        tree_id="t1",
        work_title="雨夜追魂",
        source_filename="novel.txt",
        source_text="第一章 雨夜\n他提灯走进城南义庄。",
        work_skill=_sample_work_skill(),
    )
    choices = await service.generate_next_choices(
        tree=tree,
        parent_node_id="root",
        work_skill=_sample_work_skill(),
        goal_hint="揭开铜扣上的刮痕",
    )
    assert len(choices) == 3
    assert any("揭开铜扣上的刮痕" in item.must_happen[0] for item in choices)

    updated_bible = service.update_visual_bible(
        tree,
        VisualBible(
            art_style="水墨暗调电影感",
            character_anchors=[CharacterVisualAnchor(name="沈照", appearance="青衫提灯")],
        ),
    )
    assert updated_bible.art_style == "水墨暗调电影感"
    assert tree.visual_bible.character_anchors[0].name == "沈照"
