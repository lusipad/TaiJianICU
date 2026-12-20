"""《红楼梦》同回异文。正文、回目和镜头随前文的选择一同变化。"""

from itertools import combinations

from core.models.story_tree import (
    StoryBranchNode,
    StoryEdition,
    StoryRelationshipState,
    StoryTree,
)
from pipeline.honglou_afterwords import AFTERWORD
from pipeline.honglou_cinema import chapter_beats, side_beats
from pipeline.honglou_hearth import HEARTH, NIGHT_SCHOOL
from pipeline.honglou_outcomes import TURNING_POINTS, worldline_endings
from pipeline.honglou_revisions import (
    LATE_LETTER,
    NIGHT_PLEDGE,
    RESCUE,
    RETURN_PASSAGES,
    SOUTH_EPILOGUES,
    SOUTH_PASSAGES,
    SOUTH_TITLES,
)
from pipeline.honglou_south import ORIGINS, SOUTH
from pipeline.honglou_vow import ON_THE_WAY, VOW, VOW_EDITS
from pipeline.honglou_yingchun import BASE_EDITS, SAVED_EDITS, THREAD, TITLES


def _paragraphs(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _relations(
    node: StoryBranchNode, route: tuple[int, ...]
) -> list[StoryRelationshipState]:
    names = {r.character_name: r for r in node.relationships}
    if 84 in route:
        names["贾迎春"] = StoryRelationshipState(
            character_name="贾迎春",
            trust=5,
            tension=2,
            mood="自执奁单，护住西汊"
            if node.chapter_number < 115
            else "蒙塾初开，棋友满座",
        )
    south = 89 in route or 102 in route
    if south:
        names["林黛玉"] = StoryRelationshipState(
            character_name="林黛玉",
            trust=5,
            tension=3,
            mood="折竹为盟，共计舟资"
            if node.chapter_number <= 102
            else "病中执笔，约定南归",
        )
        names["薛宝钗"] = StoryRelationshipState(
            character_name="薛宝钗", trust=4, tension=2, mood="自陈心迹，珍重知交"
        )
    if 105 in route:
        names["薛宝钗"] = StoryRelationshipState(
            character_name="薛宝钗",
            trust=5,
            tension=1,
            mood="染楼借灯，共办夜学" if south else "夫妻共事，守岁白屋",
        )
    return list(names.values())


def _portraits(node: StoryBranchNode, route: tuple[int, ...]) -> dict[str, str]:
    portraits = node.portrait_overrides.copy()
    if 84 in route:
        portraits["贾迎春"] = "/static/theater/portrait-hl-yingchun-free.webp"
    if (89 in route or 102 in route) and node.chapter_number >= 103:
        portraits["林黛玉"] = "/static/theater/portrait-hl-daiyu-oath.webp"
        portraits["薛宝钗"] = "/static/theater/portrait-hl-baochai-home.webp"
        if node.chapter_number == 103:
            portraits.pop("贾宝玉", None)
    return portraits


def _chapter(
    node: StoryBranchNode, originals: dict[int, list[str]], route: tuple[int, ...]
) -> StoryEdition:
    ch = node.chapter_number
    raw = originals[ch]
    heading, _, title = raw[0].partition("　")
    rescued = 84 in route
    south = int(89 in route) + 2 * int(102 in route)
    if south and ch >= 103:
        scene = SOUTH[ch]
        title, text, summary = scene.title, scene.text, scene.action
        if ch in ORIGINS:
            text = text.replace("@来路@", ORIGINS[ch][south - 1])
        else:
            marker, *passages = ON_THE_WAY[ch]
            text = text.replace(marker, passages[south - 1] + "\n\n" + marker, 1)
        text = text.replace("@夜学@", NIGHT_SCHOOL[ch] if 105 in route else "")
        style = "south"
    elif 105 in route:
        scene = HEARTH[ch]
        title, text, summary = scene.title, scene.text, scene.action
        style = "hearth"
    else:
        style = "saved" if rescued and ch in (85, 118, 119, 120) else "main"
        if rescued:
            title = TITLES.get(ch, title)
        edits = list((SAVED_EDITS if rescued else BASE_EDITS).get(ch, ()))
        if 89 in route:
            at, passage = VOW[ch]
            edits.append((at, at - 1, passage))
            if ch == 102:
                edits.extend(VOW_EDITS)
        if ch == 102:
            # The choice belongs at Zijuan's question, before any report of a death.
            title = "封诗匣病中还旧帕　隔夹道灯下问归人"
            edits.append((150, len(raw) - 1, ""))
        elif ch == 103:
            edits.append((1, 0, "\n\n".join(originals[102][150:174])))
        elif ch == 106:
            edits.extend(LATE_LETTER)
        paragraphs = raw.copy()
        for start, end, replacement in sorted(
            edits, key=lambda change: change[:2], reverse=True
        ):
            paragraphs[start : end + 1] = _paragraphs(replacement)
        text = "\n\n".join(paragraphs[1:])
        summary = ""
    thread = THREAD[ch] if rescued else ""
    text = text.replace("@迎春@", thread)
    lines = [f"{heading}　{title}", *_paragraphs(text)]
    labels = ["紫菱归来"] if rescued else []
    if south:
        labels.append(("木石明盟", "绛珠留春", "双信南归")[south - 1])
    if 105 in route:
        labels.append("染楼夜学" if south else "白屋守灯")
    label = " · ".join(labels) if route else node.branch_label
    return StoryEdition(
        required_flags=[TURNING_POINTS[c] for c in route],
        title=f"{heading} · {title.replace('　', ' ')}",
        text="\n\n".join(lines),
        summary=summary or lines[1][:76] + ("…" if len(lines[1]) > 76 else ""),
        branch_label=label,
        relationships=_relations(node, route),
        portrait_overrides=_portraits(node, route),
        beats=chapter_beats(ch, raw, lines, style, route),
    )


def _side_version(node: StoryBranchNode, route: tuple[int, ...]) -> StoryEdition:
    key = node.node_id.removeprefix("node_hl_")
    south = 89 in route or 102 in route
    lines = _paragraphs(node.text)
    title, action = node.title, node.choice_title
    if key == "interlude_105":
        title, action = NIGHT_PLEDGE.title, NIGHT_PLEDGE.action
        lines = [f"第105回外篇　{title}", *_paragraphs(NIGHT_PLEDGE.text)]
    elif key in RETURN_PASSAGES:
        for i, line in RETURN_PASSAGES[key].items():
            lines[i] = line
    elif key == "tale_117_b":
        lines[-1] = lines[-1].replace("宝玉早已随和尚去了", "宝玉早已回到人间")
    elif south and key in SOUTH_PASSAGES:
        title = SOUTH_TITLES.get(key, title)
        lines[0] = f"第{node.chapter_number}回外篇　{title}"
        for i, line in SOUTH_PASSAGES[key].items():
            lines[i] = line
    ending = node.ending.model_copy(deep=True) if node.ending else None
    if ending and south:
        ending.title = title
        ending.epilogue = SOUTH_EPILOGUES.get(key, ending.epilogue)
        if key in {"tale_104_path", "tale_105_a"}:
            slug = key.removeprefix("tale_").replace("_", "-")
            ending.image_url = f"/static/theater/hl-parallel-ending-{slug}.webp"
    label = "染楼夜学" if node.chapter_number == 105 else node.branch_label
    return StoryEdition(
        required_flags=[TURNING_POINTS[c] for c in route],
        title=title,
        choice_title=action,
        branch_label=label,
        summary=lines[1][:76] + ("…" if len(lines[1]) > 76 else ""),
        text="\n\n".join(lines),
        beats=side_beats(
            node,
            len(lines),
            alternate=key
            in {"interlude_104", "interlude_105", "tale_104_path", "tale_105_a"},
        ),
        relationships=_relations(node, route),
        portrait_overrides=_portraits(node, route),
        ending=ending,
    )


def _turns(tree: StoryTree) -> None:
    finale = tree.nodes["node_hl_ch120"]
    if finale.ending and finale.ending.epilogue.startswith("从第八十一回芙蓉花前改诔"):
        finale.ending.epilogue = (
            "有个抄书的，抄到末了，见纸还剩下一张，便问那僧人：“这张也钉上么？”"
            "那僧人道：“你且留着。”过了一冬，那纸果然白白的。"
            "开春晒书，忽见纸背密密麻麻，都是人名。拿到日头底下一照，原来是上页的墨透过来了。"
            "他把书合上，将那一张也钉了进去。"
        )
    fates = worldline_endings()
    replaced = {v.ending_code for v in fates}
    finale.ending_variants = [
        *fates,
        *(v for v in finale.ending_variants if v.ending_code not in replaced),
    ]
    finale.branch_label = (
        f"返青埂顽石完劫 · {len(finale.ending_variants) + 1} 重全本结局"
    )
    for ch in TURNING_POINTS:
        entry = tree.nodes[f"node_hl_interlude_{ch}"]
        following = entry.choices[0]
        following.title = f"带着这次选择，续读第 {ch + 1} 回"
        following.hook_excerpt = {
            84: "去接迎春出孙府，听她亲口议和离。",
            89: "一道算清赴姑苏的水脚钱，看看一纸船契能保住什么。",
            102: "天快亮了，听黛玉说完她压在心里的半句话。",
            105: "半件夹袄还没补好，金陵的急信先到了。",
        }[ch]
        parent = tree.nodes[f"node_hl_ch{ch}"]
        choice = next(c for c in parent.choices if entry.node_id in c.child_node_ids)
        choice.consequences = [f"第 {ch + 1} 回起改写正文，也可沿外篇读到三种结局"]
        if ch == 102 and entry.text.startswith("因果插幕 破礼法闯潇湘馆"):
            choice.title = entry.choice_title = "让雪雁即刻去叫宝玉，送回旧帕，连夜请医"
            entry.title = "因果插幕 · 闯西屋双帕归来，听竹声一灯未灭"
            entry.text = "因果插幕 闯西屋双帕归来 听竹声一灯未灭\n\n" + RESCUE
            entry.summary = choice.hook_excerpt = (
                "这回雪雁没有等到那阵风吹过去。宝玉赶在灯芯结花之前，回到西屋。"
            )
            choice.emotional_direction = entry.summary
            parent.choices[0].title = "依黛玉的话，让她今夜静养"
            parent.choices[
                0
            ].hook_excerpt = "紫鹃坐回脚踏上，雪雁仍旧守着药炉，隔壁那盏灯还亮着。"
        if ch == 105 and "喜烛将燃尽时" in entry.text:
            entry.text = entry.text.replace(
                "喜烛将燃尽时", "且将平儿这封信按下。原来前夜喜烛将燃尽时", 1
            )
        if ch == 89:
            entry.text = entry.text.replace(
                "听见暖阁暗议婚盟那夜", "这话却须从头一夜说起。听见暖阁暗议婚盟那夜", 1
            )

    for definition in tree.fate_flags:
        if definition.source_chapter == 105:
            definition.label = "寒渡归灯 · 白屋或夜学"
            definition.summary = (
                "白屋中与宝钗相扶持。若黛玉尚在，则与宝钗在染楼办女学。"
            )
        elif definition.source_chapter == 102:
            definition.summary = (
                "在紫鹃问要不要去叫人的当口，请宝玉送回诗帕，连夜延医。"
            )


def apply_worldlines(
    tree: StoryTree, chapters: tuple[tuple[int, str, str], ...]
) -> None:
    """Upgrade the bundled edition once. Keep the IDs of pre-existing choices and saves."""
    _turns(tree)
    originals = {ch: _paragraphs(body) for ch, _, body in chapters}
    for ch in range(82, 121):
        node = tree.nodes[f"node_hl_ch{ch}"]
        for echo in node.butterfly_echoes:
            if echo.flag_id.startswith("hl_flag_tale_"):
                source = int(echo.flag_id.rsplit("_", 1)[1])
                echo.passage = echo.note + AFTERWORD[source]
        if _paragraphs(node.text) != originals[ch]:
            continue
        # The plain text remains the default route for clients without a save.
        base = _chapter(node, originals, ())
        node.title, node.text, node.summary = base.title, base.text, base.summary
        node.chapter_subtitle = base.title.partition(" · ")[2].replace(" ", " · ")
        if (
            node.media.source_mode == "builtin_asset"
            and not node.media.video_url
            and all(
                b.media.source_mode == "builtin_asset" and not b.media.video_url
                for b in node.beats
            )
        ):
            node.beats = base.beats
            node.media = base.beats[0].media.model_copy(
                update={"music_url": node.media.music_url}
            )
        active = [c for c in TURNING_POINTS if c < ch]
        node.editions = [
            _chapter(node, originals, route)
            for count in range(len(active), 0, -1)
            for route in combinations(active, count)
        ]
    for node in tree.nodes.values():
        key = node.node_id.removeprefix("node_hl_")
        if key.startswith(("tale_", "interlude_")):
            lines = _paragraphs(node.text)
            if len(lines) < 3 or not lines[0].startswith(("第", "因果插幕")):
                continue
            if (
                len(node.beats) == 1
                and node.beats[0].media.source_mode == "builtin_asset"
                and not node.beats[0].media.video_url
            ):
                node.beats = side_beats(node, len(lines))
                if (
                    node.media.source_mode == "builtin_asset"
                    and not node.media.video_url
                ):
                    node.media = node.beats[0].media.model_copy(
                        update={"music_url": node.media.music_url}
                    )
            if node.chapter_number >= 103:
                people = {r.character_name for r in node.relationships}
                returns = key in RETURN_PASSAGES or key == "tale_117_b"
                routes: list[tuple[int, ...]] = []
                if node.chapter_number > 105 and "薛宝钗" in people:
                    routes.extend([(89, 105), (102, 105), (105,)])
                if (
                    returns
                    or key in SOUTH_PASSAGES
                    or key == "interlude_105"
                    or node.chapter_number == 104
                    or people.intersection({"薛宝钗", "林黛玉"})
                ):
                    routes.extend([(89,), (102,)])
                if returns:
                    routes.extend([(84,), (105,)])
                node.editions = [
                    _side_version(node, route) for route in dict.fromkeys(routes)
                ]
        for clue in node.clues:
            if clue.clue_id == "hl_clue_handkerchief":
                clue.summary = (
                    "黛玉封好诗匣，将两方题诗旧帕交与宝玉。夹道对面的灯还亮着。"
                )
            elif clue.clue_id == "hl_clue_jade_box":
                clue.summary = "玉匣旁一封家书。是辞行，是归期，父子各有一番话要说。"
        for choice in node.choices:
            if (
                choice.id.startswith("hl_fork_ch")
                or choice.id == "hl_epilogue_after_120"
            ):
                choice.is_custom_action = True
            if not choice.child_node_ids:
                continue
            target = tree.nodes.get(choice.child_node_ids[0])
            if (
                target
                and target.node_id.startswith("node_hl_")
                and choice.id.startswith("hl_")
            ):
                if not choice.preview_image_url or choice.preview_image_url.startswith(
                    "/static/theater/"
                ):
                    choice.preview_image_url = target.media.image_url
                if (
                    target.chapter_number > node.chapter_number
                    and node.chapter_number not in TURNING_POINTS
                ):
                    choice.hook_excerpt = target.summary
                if target.node_id == "node_hl_ch102":
                    choice.title = "续读 · " + target.title
                    choice.hook_excerpt = choice.emotional_direction = target.summary
