import asyncio
from itertools import combinations
from pathlib import Path

from core.models.story_tree import StoryBranchNode, StoryEdition
from pipeline.honglou_theater_script import (
    build_honglou_complete_tree,
    expand_honglou_tree,
)
from pipeline.story_tree import StoryTreeService


def test_a_saved_life_changes_the_manuscript_and_not_just_the_curtain() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    flags = {f.source_chapter: f.flag_id for f in tree.fate_flags}
    choice = tree.nodes["node_hl_ch102"].text
    assert "二爷迟了" not in choice
    assert "二爷迟了" in tree.nodes["node_hl_ch103"].text
    for count in range(5):
        for selected in combinations((84, 89, 102, 105), count):
            active = {flags[n] for n in selected}
            route = [
                tree.nodes[f"node_hl_ch{n}"].for_flags(active) for n in range(103, 121)
            ]
            if 89 in selected or 102 in selected:
                assert "二爷迟了" not in route[0].text
                assert "黛玉" in route[0].text and "黛玉" in route[-1].text
                assert "白屋成婚" not in route[1].title
                assert (
                    "薛宝钗"
                    in tree.nodes["node_hl_interlude_105"]
                    .for_flags(active)
                    .beats[0]
                    .focus_characters
                )
                for chapter in route:
                    assert "黛玉死后" not in chapter.text
                    assert "宝二奶奶" not in chapter.text
                    assert len(chapter.text) > 1000
            if 84 in selected:
                assert "和离" in tree.nodes["node_hl_ch85"].for_flags(active).text
                assert "迎春" in route[-1].text
            if 105 in selected:
                assert "宝钗" in route[-1].text
    assert "二爷迟了" in tree.nodes["node_hl_ch103"].text
    for n in range(103, 121):
        chapter = tree.nodes[f"node_hl_ch{n}"]
        assert (
            len(
                {
                    chapter.for_flags({flags[i] for i in choices}).text
                    for choices in ((89,), (102,), (89, 102))
                }
            )
            == 3
        )


def test_routes_keep_original_numbering_and_each_has_its_own_finale() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    flags = {f.source_chapter: f.flag_id for f in tree.fate_flags}
    target = "node_hl_ch120"
    finale = tree.nodes[target]
    outcomes = set()
    for count in range(5):
        for selected in combinations((84, 89, 102, 105), count):
            active = {flags[n] for n in selected}
            chapters = tree.path_to(target, flags=active)
            assert len(chapters) == 40 + len(active)
            assert [
                n.chapter_number for n in chapters if n.converges_to_node_id
            ] == list(selected)
            assert [
                n.chapter_number for n in chapters if not n.converges_to_node_id
            ] == list(range(81, 121))
            manuscript = tree.compile_manuscript(target, fmt="md", flags=active)
            if 89 in selected or 102 in selected:
                assert "二爷迟了" not in manuscript and "白屋成婚" not in manuscript
                assert "泛姑苏木石听新声" in manuscript
                assert ("借染楼三人议夜书" in manuscript) == (105 in selected)
            elif 105 in selected:
                assert "白屋春双手启新书" in manuscript
            elif 84 in selected:
                assert "开绣户春到紫菱洲" in manuscript
            else:
                assert "青埂顽石完劫" in manuscript
            match = finale.for_flags(active).ending
            assert match
            assert match.epilogue in manuscript
            outcomes.add(match.ending_code)
    assert len(outcomes) == 16


def test_all_thirty_nine_stories_offer_three_independent_endings() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    stats = tree.exploration_stats()
    assert stats["explored_choices"] == stats["total_choices"] == 277
    for ch in range(81, 120):
        start = tree.nodes[f"node_hl_interlude_{ch}"]
        queue = [start]
        ends = set()
        while queue:
            node = queue.pop()
            if node.ending:
                ends.add(node.ending.ending_code)
            for choice in node.choices:
                for target in choice.child_node_ids:
                    if target != start.converges_to_node_id:
                        queue.append(tree.nodes[target])
        assert len(ends) == 3, ch


def test_proposing_new_choices_retains_all_written_routes() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    service = StoryTreeService()
    chapter = tree.nodes["node_hl_ch103"]
    written = [choice for choice in chapter.choices if choice.child_node_ids]
    for _ in range(2):
        added = asyncio.run(
            service.generate_next_choices(
                tree=tree,
                parent_node_id=chapter.node_id,
                flags={"hl_flag_kept_handkerchief"},
            )
        )
        assert len(added) == 3
        assert chapter.choices == written + added
        assert "我醒了，明儿还要听的" in added[0].hook_excerpt


def test_all_smaller_decisions_have_an_in_story_consequence() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    smaller = [
        flag for flag in tree.fate_flags if flag.flag_id.startswith("hl_flag_tale_")
    ]
    assert len(smaller) == 35
    for flag in smaller:
        [(chapter, echo)] = [
            (node, e)
            for node in tree.nodes.values()
            for e in node.butterfly_echoes
            if e.flag_id == flag.flag_id
        ]
        assert chapter.chapter_number > flag.source_chapter
        assert len(echo.passage) > 130
        assert echo.passage not in chapter.text
        changed = chapter.for_flags({flag.flag_id})
        assert changed.text.count(echo.passage) == 1
        assert changed.beats[-1].end_paragraph + 1 == len(
            [p for p in changed.text.splitlines() if p.strip()]
        )


def test_worldline_illustrations_cover_the_exact_text() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    people = {p.name for p in tree.visual_bible.character_anchors}
    urls: set[str] = set()
    for node in tree.nodes.values():
        main = node.node_id == "root" or node.node_id.startswith("node_hl_ch")
        assert len(node.beats) == (8 if main else 2)
        versions: list[StoryBranchNode | StoryEdition] = [node, *node.editions]
        for variant in versions:
            assert len(variant.beats) >= (4 if main else 2)
            assert "@" not in variant.text
            assert len(set(b.beat_id for b in variant.beats)) == len(variant.beats)
            lines = [line for line in variant.text.splitlines() if line.strip()]
            position = 0
            for shot in variant.beats:
                assert shot.start_paragraph == position
                assert shot.end_paragraph >= position
                assert set(shot.focus_characters) <= people
                assert shot.media.image_url and shot.media.vertical_image_url
                assert shot.media.image_url != shot.media.vertical_image_url
                urls.update([shot.media.image_url, shot.media.vertical_image_url])
                position = shot.end_paragraph + 1
            assert position == len(lines)
            if variant.ending:
                assert variant.ending.image_url
                urls.add(variant.ending.image_url)
    webapp = Path(__file__).resolve().parents[1] / "webapp"
    assert all(
        url.startswith("/static/theater/") and (webapp / url.lstrip("/")).is_file()
        for url in urls
    )


def test_opening_passage_and_title_use_one_shot_even_after_rejoining() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    tales = {
        f.flag_id for f in tree.fate_flags if f.flag_id.startswith("hl_flag_tale_")
    }
    for n in tree.path_to("node_hl_ch120"):
        for active in [set(), *(set(v.required_flags) for v in n.editions)]:
            for flags in (active, active | tales):
                edition = n.for_flags(flags)
                assert edition.beats[0].end_paragraph >= 1, (n.node_id, flags)
                assert all(
                    prev.end_paragraph + 1 == curr.start_paragraph
                    for prev, curr in zip(edition.beats, edition.beats[1:])
                )
                assert (
                    edition.beats[-1].end_paragraph
                    == len([p for p in edition.text.splitlines() if p.strip()]) - 1
                )


def test_other_worlds_cannot_replace_the_book_in_the_writer() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    flags = ["hl_flag_kept_handkerchief"]
    node = tree.nodes["node_hl_ch103"]
    old = node.text
    StoryTreeService().update_node_text(
        tree=tree,
        node_id=node.node_id,
        new_text="沿夹道重回西屋。",
        edition_flags=flags,
    )
    assert node.for_flags(set(flags)).text == "沿夹道重回西屋。"
    assert node.text == old
    assert node.for_flags({"hl_flag_mushi_vow"}).text != "沿夹道重回西屋。"
    assert not expand_honglou_tree(tree)
    assert node.for_flags(set(flags)).text == "沿夹道重回西屋。"
