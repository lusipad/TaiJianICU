"""《红楼梦》五折连映。沿用全本的回目、原文、改命条件和结局。"""

from __future__ import annotations

import json
from pathlib import Path

from core.models.published_work import ReaderWorkDetail
from core.models.story_tree import StoryBranchNode, StoryButterflyEcho, StoryEdition

DECISIONS = (81, 84, 89, 102, 105)
CHAPTERS = (81, 84, 85, 89, 102, 103, 105, 120)


def build_honglou_focus(work: ReaderWorkDetail, static_dir: Path) -> ReaderWorkDetail:
    lines = json.loads((static_dir / "honglou-focus.json").read_text(encoding="utf-8"))
    book = work.model_copy(deep=True)
    tree = book.tree
    tree.tree_id = "honglou_focus"
    book.title = tree.work_title = "红楼梦·五折连映"
    book.subtitle = "从芙蓉诔到一盏灯 · 五处抉择 · 十六种收场"
    book.synopsis = "留一根线，送一颗棋子，藏一张船契。紫鹃站在门前，东屋的灯还亮着。"
    book.play_url += "?focus=1"
    book.estimated_minutes = 4
    book.allow_reader_branching = False
    tree.active_node_id = tree.root_node_id
    tree.fate_flags = [f for f in tree.fate_flags if f.source_chapter in DECISIONS]
    thread = next(f for f in tree.fate_flags if f.source_chapter == 81)
    thread.summary = "把晴雯的针线留下。卷终时，且看是谁来装订这部书。"
    main = [tree.root_node_id, *(f"node_hl_ch{n}" for n in CHAPTERS[1:])]
    ids = main + [f"node_hl_interlude_{n}" for n in DECISIONS]
    tree.nodes = {key: tree.nodes[key] for key in ids}

    for i, node_id in enumerate(main):
        node = tree.nodes[node_id]
        node.parent_id = main[i - 1] if i else None
        if i == len(main) - 1:
            break
        following = tree.nodes[main[i + 1]]
        node.choices = node.choices[:2 if node.chapter_number in DECISIONS else 1]
        connects = [node]
        if node.chapter_number in DECISIONS:
            detour = tree.nodes[f"node_hl_interlude_{node.chapter_number}"]
            detour.converges_to_node_id = following.node_id
            detour.choices = detour.choices[:1]
            connects.append(detour)
        for origin in connects:
            onward = origin.choices[0]
            onward.child_node_ids = [following.node_id]
            onward.title = "接看 · " + following.title
            onward.hook_excerpt = following.summary
            onward.preview_image_url = following.media.image_url

    end = tree.nodes[main[-1]]
    end.choices = []
    end.ending_variants = [v for v in end.ending_variants if v.ending_code in lines]
    book.total_endings = len(end.ending_variants) + 1
    book.total_nodes = book.completed_nodes = len(tree.nodes)
    for node in tree.nodes.values():
        node.butterfly_echoes = []
        editions: list[StoryBranchNode | StoryEdition] = [node, *node.editions]
        for edition in editions:
            if node is end:
                # All endings share the stone as a bookend, even when Baoyu stays at home.
                edition.beats = [end.beats[0].model_copy(deep=True)]
            else:
                edition.beats = [b for b in edition.beats if Path(b.media.image_url or "").stem in lines]
            edition.beats[0].start_paragraph = 0
            for left, right in zip(edition.beats, edition.beats[1:]):
                left.end_paragraph = right.start_paragraph - 1
            edition.beats[-1].end_paragraph = len([p for p in edition.text.splitlines() if p.strip()]) - 1
        node.media.image_url = node.beats[0].media.image_url
        node.media.vertical_image_url = node.beats[0].media.vertical_image_url

    end.butterfly_echoes = [
        StoryButterflyEcho(
            flag_id="hl_flag_tale_81",
            title="雀裘余线",
            note="针线留到了合卷的时候。",
            passage="麝月拿过线板来，道：“认得这两针罢？书是今儿才钉的，线还是晴雯的。”",
        )
    ]
    return book
