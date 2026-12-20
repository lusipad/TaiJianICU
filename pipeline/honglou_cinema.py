"""按段落装配纸本、异文与外篇的横竖两套分镜。"""

from core.models.story_tree import StoryBranchNode, StoryNodeMedia, StoryVisualBeat
from pipeline.honglou_cuts import CUTS
from pipeline.honglou_hearth import HEARTH_CUTS, NIGHT_SCHOOL
from pipeline.honglou_south import SOUTH_CUTS
from pipeline.honglou_vow import VOW
from pipeline.honglou_yingchun import SAVED_CUTS, THREAD


def _beat(key: str, label: str, names: str, start: int, end: int) -> StoryVisualBeat:
    return StoryVisualBeat(
        beat_id="hl_" + key.removeprefix("hl-").replace("-", "_") + f"_{start}",
        start_paragraph=start,
        end_paragraph=end,
        label=label,
        focus_characters=names.split("、"),
        media=StoryNodeMedia(
            image_url=f"/static/theater/{key}.webp",
            vertical_image_url=f"/static/theater/{key}-tall.webp",
            source_mode="builtin_asset",
            image_status="ready",
            image_provider="builtin:imagegen",
        ),
    )


def side_beats(
    node: StoryBranchNode, length: int, *, alternate: bool = False
) -> list[StoryVisualBeat]:
    slug = node.node_id.removeprefix("node_hl_").replace("_", "-")
    first = node.beats[0]
    key = "hl-parallel-" if alternate else "hl-scene-"
    new_cut = alternate and slug != "tale-104-path"
    cut = (length + 1) // 2
    names = "、".join(first.focus_characters)
    title = node.title.split(" · ")[-1].split("　")
    if alternate and slug.startswith(("interlude-104", "tale-104")):
        names = "薛宝钗、莺儿"
    if slug == "interlude-105" and alternate:
        title = ["分烛", "夜学"]
    if slug == "interlude-104" and alternate:
        title = ["空帖", "家书"]
    if slug == "tale-105-a" and alternate:
        title = ["借名", "落款"]
    if slug == "interlude-102":
        title = ["送帕", "续灯"]
    return [
        _beat(key + slug, title[0], names, 0, cut - 1),
        _beat(
            ("hl-parallel-cut-" if new_cut else "hl-cut-") + slug,
            title[-1],
            names,
            cut,
            length - 1,
        ),
    ]


def chapter_beats(
    ch: int, raw: list[str], lines: list[str], style: str, route: tuple[int, ...]
) -> list[StoryVisualBeat]:
    # Changed passages can move the cut by many paragraphs. Match against the
    # chapter being read, then close each shot immediately before its successor.
    cues: dict[int, tuple[str, str, str]] = {}
    if style == "main":
        positions = {line: i for i, line in enumerate(lines)}
        for start, label, cast in CUTS[ch]:
            group = f"hl-cut-{ch}-{start}" if start else f"hl-scene-{ch}"
            if start == 0:
                cues[0] = group, label, cast
                continue
            # Fall forward past a suppressed sentence to the next surviving line.
            at = next(
                (positions[t] for t in raw[start : start + 9] if t in positions), None
            )
            if at is not None:
                cues[at] = group, label, cast
    else:
        script = {"south": SOUTH_CUTS, "hearth": HEARTH_CUTS, "saved": SAVED_CUTS}[
            style
        ]
        for i, (marker, label, cast) in enumerate(script[ch], 1):
            start = next(j for j, p in enumerate(lines) if p.startswith(marker))
            cues[start] = f"hl-{style}-{ch}-{i}", label, cast

    inserts: list[tuple[str, str, str, str]] = []
    if 84 in route:
        inserts.append((THREAD[ch], f"hl-yingchun-{ch}", "西汊人家", "贾迎春、绣橘"))
    if 89 in route and ch in VOW:
        inserts.append((VOW[ch][1], f"hl-vow-{ch}", "归舟有信", "林黛玉、贾宝玉"))
    if 105 in route and style == "south":
        inserts.append(
            (NIGHT_SCHOOL[ch], f"hl-school-{ch}", "染楼夜学", "薛宝钗、莺儿")
        )
    for story, filename, label, cast in inserts:
        paragraphs = [s.strip() for s in story.splitlines() if s.strip()]
        start = lines.index(paragraphs[0])
        after = start + len(paragraphs)
        if after < len(lines) - 1 and after not in cues:
            cues[after] = cues[max(i for i in cues if i <= start)]
        # The title is part of the opening shot. Offline reading hides that line.
        cues[0 if start == 1 else start] = filename, label, cast
    starts = sorted(cues)
    return [
        _beat(*cues[i], i, stop - 1)
        for i, stop in zip(starts, starts[1:] + [len(lines)])
    ]
