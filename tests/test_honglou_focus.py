import json
from itertools import product
from pathlib import Path

from pipeline.honglou_focus import DECISIONS, build_honglou_focus
from pipeline.reader_catalog import (
    build_builtin_honglou_record,
    build_fresh_builtin_honglou_tree,
    build_reader_work_detail,
)


def test_five_decisions_lead_to_sixteen_endings_without_changing_the_book() -> None:
    static = Path(__file__).resolve().parents[1] / "webapp/static"
    original = build_reader_work_detail(
        build_builtin_honglou_record(), build_fresh_builtin_honglou_tree(), server_llm_configured=False
    )
    feature = build_honglou_focus(original, static)
    tree = feature.tree
    lines = json.loads((static / "honglou-focus.json").read_text(encoding="utf-8"))
    audio = json.loads((static / "honglou-focus-audio.json").read_text(encoding="utf-8"))
    assert len(original.tree.nodes) == 239
    assert len(original.tree.fate_flags) == 39
    assert len(tree.nodes) == 13
    assert set(lines) == set(audio)
    for key, rows in lines.items():
        assert len(audio[key]) == len(rows) + 1
        assert audio[key][0] == 0
        assert sorted(set(audio[key])) == audio[key]
        recording = static / "theater" / ("hl-voice-spot-" + key.replace("@", "-") + ".ogg")
        assert recording.read_bytes().startswith(b"OggS")

    seen: set[str] = set()
    endings: set[str] = set()
    for picks in product((0, 1), repeat=len(DECISIONS)):
        selected = dict(zip(DECISIONS, picks, strict=True))
        active: set[str] = set()
        reached = []
        node_id = tree.root_node_id
        while True:
            node = tree.nodes[node_id].for_flags(active)
            assert node_id not in reached
            reached.append(node_id)
            seen.update(Path(b.media.image_url or "").stem for b in node.beats)
            if node.chapter_number == 85:
                assert ("还婚书" in node.title) == bool(selected[84])
            if node.chapter_number == 103:
                assert ("二爷迟了" not in node.text) == bool(selected[89] or selected[102])
            if node.ending:
                assert node.chapter_number == 120
                assert ("书是今儿才钉的" in node.text) == bool(selected[81])
                assert node.ending.ending_code in lines
                endings.add(node.ending.ending_code)
                break
            choices = [c for c in node.choices if c.child_node_ids]
            assert len(choices) == (2 if node_id in {f.source_node_id for f in tree.fate_flags} else 1)
            choice = choices[selected[node.chapter_number]] if len(choices) > 1 else choices[0]
            active.difference_update(choice.clears_flags)
            active.update(choice.grants_flags)
            node_id = choice.child_node_ids[0]
        assert sum(tree.nodes[n].chapter_number in DECISIONS and not tree.nodes[n].grants_flags for n in reached) == 5

    assert len(endings) == feature.total_endings == 16
    assert seen == {key for key in lines if not key.startswith("hl_") and "@" not in key}
