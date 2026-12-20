from pathlib import Path
from unittest.mock import patch

from pipeline.honglou_theater_script import build_honglou_complete_tree, expand_honglou_tree


def test_illustrated_edition_has_unique_art_and_matching_cast() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    static = Path(__file__).resolve().parents[1] / "webapp" / "static"
    cast = {anchor.name: anchor.portrait_url for anchor in tree.visual_bible.character_anchors}
    assert {
        "林黛玉",
        "薛宝钗",
        "贾元春",
        "贾迎春",
        "贾探春",
        "贾惜春",
        "史湘云",
        "妙玉",
        "王熙凤",
        "贾巧姐",
        "李纨",
        "秦可卿",
    } <= cast.keys()
    assert len(cast) == len(set(cast.values())) == 65
    opening = tree.nodes["node_hl_interlude_81"]
    assert opening.portrait_overrides["麝月"].endswith("/portrait-hl-sheyue-thread.webp")
    assert opening.beats[0].focus_characters == ["麝月", "花袭人"]
    scenes = set()
    endings = set()
    portraits = set(cast.values())
    music = set()
    for node in tree.nodes.values():
        scenes.add(node.media.image_url)
        music.add(node.media.music_url)
        assert node.beats[0].media.image_url == node.media.image_url
        for beat in node.beats:
            assert set(beat.focus_characters) <= cast.keys()
        assert node.portrait_overrides.keys() <= cast.keys()
        portraits.update(node.portrait_overrides.values())
        for ending in [node.ending, *node.ending_variants]:
            if ending:
                endings.add(ending.image_url)
        for choice in node.choices:
            if choice.child_node_ids:
                assert choice.preview_image_url == tree.nodes[choice.child_node_ids[0]].media.image_url
    assert len(scenes) == 239
    assert len(endings) == 141
    assert scenes.isdisjoint(endings)
    assert len(portraits) == 89
    assert len(music) == 3
    for url in scenes | endings | portraits | music:
        assert url and url.startswith("/static/theater/")
        assert 10_000 < (static / url.removeprefix("/static/")).stat().st_size <= 1.2 * 1024 * 1024


def test_every_chapter_has_a_playable_detour_and_a_way_back() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou", source_run_id="preview")
    spine = tree.path_to("node_hl_ch120")
    assert [node.chapter_number for node in spine] == list(range(81, 121))
    assert len(tree.fate_flags) == 39
    flags = {flag.source_chapter: flag for flag in tree.fate_flags}
    for chapter, following in zip(spine, spine[1:]):
        flag = flags[chapter.chapter_number]
        assert flag.source_node_id == chapter.node_id
        canon, detour = [c for c in chapter.choices if c.child_node_ids]
        assert canon.child_node_ids == [following.node_id]
        assert canon.clears_flags == detour.grants_flags == [flag.flag_id]
        entry = tree.nodes[detour.child_node_ids[0]]
        assert entry.grants_flags == [flag.flag_id]
        assert entry.converges_to_node_id == following.node_id
        assert entry.choices[0].child_node_ids == [following.node_id]
        assert not entry.choices[0].clears_flags
        assert any(
            e.flag_id == flag.flag_id
            for later in spine
            if later.chapter_number > chapter.chapter_number
            for e in later.butterfly_echoes
        )


def test_opening_art_tracks_the_characters_in_each_passage() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou_dream")
    root = tree.nodes["root"]
    paragraphs = [line.strip() for line in root.text.splitlines() if line.strip()]
    for index, paragraph in enumerate(paragraphs):
        beats = [b for b in root.beats if b.start_paragraph <= index <= b.end_paragraph]
        assert len(beats) == 1, paragraph[:30]
    assert root.beats[0].focus_characters == ["贾宝玉", "花袭人"]
    assert root.beats[1].focus_characters == ["贾宝玉"]
    assert root.beats[2].focus_characters == ["贾宝玉", "林黛玉"]
    assert len({b.media.image_url for b in root.beats}) == 8
    assert root.media.vertical_image_url == root.beats[0].media.vertical_image_url
    static = Path(__file__).resolve().parents[1] / "webapp"
    vertical = {b.media.vertical_image_url for b in root.beats if b.media.vertical_image_url}
    assert len(vertical) == 8
    for beat in root.beats:
        assert beat.media.image_url
        assert (static / beat.media.image_url.lstrip("/")).is_file()
        if beat.media.vertical_image_url:
            assert (static / beat.media.vertical_image_url.lstrip("/")).is_file()
    assert not expand_honglou_tree(tree)


def test_saved_opening_gets_new_scenes_unless_director_changed_a_shot() -> None:
    with patch("pipeline.honglou_art._illustrate_opening", return_value=False):
        tree = build_honglou_complete_tree(tree_id="honglou_dream")
    assert len(tree.nodes["root"].beats) == 2
    custom = tree.model_copy(deep=True)
    user_media = custom.nodes["root"].beats[1].media
    user_media.image_url = "/api/runs/preview/media/mine.jpg"
    user_media.source_mode = "manual_upload"
    assert not expand_honglou_tree(custom)
    assert custom.nodes["root"].beats[1].media.image_url == "/api/runs/preview/media/mine.jpg"
    assert expand_honglou_tree(tree)
    assert len(tree.nodes["root"].beats) == 8


def test_every_prebuilt_route_reaches_a_distinct_ending_without_a_key() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou", source_run_id="preview")
    static = Path(__file__).resolve().parents[1] / "webapp" / "static"
    visited = set()
    endings = set()
    forks = 0

    def visit(node_id: str) -> None:
        nonlocal forks
        if node_id in visited:
            return
        node = tree.nodes[node_id]
        assert node.status in {"root", "completed"}
        assert node.source_run_id == "preview"
        assert node.text and node.media.image_url
        assert (static / node.media.image_url.removeprefix("/static/")).is_file()
        ready = [c for c in node.choices if c.child_node_ids]
        if node.ending:
            assert not ready
            assert node.ending.epilogue
            assert all(v.epilogue for v in node.ending_variants)
            for code in [node.ending.ending_code, *(v.ending_code for v in node.ending_variants)]:
                assert code not in endings
                endings.add(code)
        else:
            assert len(ready) in (2, 3)
            forks += 1
        for choice in ready:
            assert not choice.required_clue_ids
            (child_id,) = choice.child_node_ids
            child = tree.nodes[child_id]
            if child_id != node.converges_to_node_id:
                assert child.parent_id == node_id
                assert child.choice_id == choice.id
            visit(child_id)
        visited.add(node_id)

    visit(tree.root_node_id)
    assert visited == set(tree.nodes)
    assert len(visited) == 239
    assert forks == 121
    assert len(endings) == 141
    stories = [
        n.text.partition("\n\n")[2]
        for n in tree.nodes.values()
        if n.node_id.startswith(("node_hl_tale_", "node_hl_interlude_"))
    ]
    assert len(set(stories)) == 199
    assert min(map(len, stories)) >= 280


def test_all_finale_conditions_can_be_met_without_shadowing() -> None:
    tree = build_honglou_complete_tree(tree_id="honglou")
    finale = tree.nodes["node_hl_ch120"]
    flags = {f.source_chapter: f.flag_id for f in tree.fate_flags}

    def resolve(*chapters: int) -> str:
        active = {flags[ch] for ch in chapters}
        for variant in finale.ending_variants:
            if not active.issuperset(variant.required_flags):
                continue
            if variant.any_flags and active.isdisjoint(variant.any_flags):
                continue
            if len(active.intersection(variant.counted_flags)) >= variant.min_flags:
                return variant.ending_code
        assert finale.ending
        return finale.ending.ending_code

    assert resolve() == resolve(81, 82, 83) == "hl_ending_true_120"
    assert resolve(84, 89, 102, 105) == "hl_ending_grand_harmony"
    assert resolve(84, 89, 105) == "hl_ending_two_schools"
    assert resolve(84, 81, 92, 106) == "hl_ending_alt_reform"
    assert resolve(89) == "hl_ending_alt_south"
    assert resolve(102) == "hl_ending_unsealed"
    assert resolve(105) == "hl_ending_alt_hearth"
    assert resolve(81, 92, 106) == "hl_ending_book_81"
    assert resolve(92, 106, 110) == "hl_ending_true_120"
    by_id = {v: k for k, v in flags.items()}
    used = set()
    for variant in finale.ending_variants:
        used.update(variant.required_flags + variant.any_flags + variant.counted_flags)
        selected = variant.required_flags + variant.any_flags[:1] + variant.counted_flags[: variant.min_flags]
        assert resolve(*(by_id[flag] for flag in selected)) == variant.ending_code
    assert used == set(by_id)


def test_upgrade_preserves_saved_edits_and_reader_branches() -> None:
    with patch("pipeline.honglou_theater_script.expand_honglou_tree"):
        tree = build_honglou_complete_tree(tree_id="honglou")
    assert len(tree.nodes) == 44
    root = tree.nodes["root"]
    root.text = "保留读者校订"
    root.media.image_url = "/api/runs/preview/media/custom.png"
    root.choices[-1].child_node_ids.append("custom")
    tree.nodes["custom"] = root.model_copy(update={"node_id": "custom", "parent_id": "root"})
    tree.active_node_id = "custom"
    assert expand_honglou_tree(tree)
    assert not expand_honglou_tree(tree)
    assert tree.active_node_id == "custom"
    assert tree.nodes["root"].text == "保留读者校订"
    assert tree.nodes["root"].media.image_url == "/api/runs/preview/media/custom.png"
    assert tree.nodes["node_hl_ch82"].media.image_url == "/static/theater/hl-scene-82.webp"
    assert tree.nodes["root"].choices[-1].child_node_ids == ["custom"]
    assert len(tree.nodes) == 240
    assert len(tree.fate_flags) == 39
    assert len(tree.nodes["node_hl_ch120"].ending_variants) == 23
