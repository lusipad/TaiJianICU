from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

from core.models.story_tree import (
    CharacterVisualAnchor,
    StoryBranchNode,
    StoryButterflyEcho,
    StoryChoiceOption,
    StoryClueItem,
    StoryEndingInfo,
    StoryEndingVariant,
    StoryFateFlagDef,
    StoryNodeMedia,
    StoryRelationshipState,
    StoryTree,
    StoryVisualBeat,
    VisualBible,
)
from pipeline.honglou_art import apply_honglou_art
from pipeline.honglou_fall import TALES as FALL
from pipeline.honglou_farewell import TALES as FAREWELL
from pipeline.honglou_garden import TALES as GARDEN
from pipeline.honglou_pivots import PIVOTS
from pipeline.honglou_stone import TALES as STONE
from pipeline.honglou_survivors import TALES as SURVIVORS
from pipeline.honglou_tales import FINALES, Scene

_REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_honglou_volumes_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "examples" / "hongloumeng_81_120_gpt56_sol_medium"
        if bundled.is_dir():
            return bundled
    return _REPO_ROOT / "examples" / "hongloumeng_81_120_gpt56_sol_medium"


_HONGLOU_VOLUMES_DIR = _resolve_honglou_volumes_dir()
_CHAPTER_HEADER_RE = re.compile(r"^(第[八九百一二三四五六七八九十零]+回[^\n]*)$", re.M)

_CN_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}


def _parse_cn_chapter_num(header: str, fallback: int) -> int:
    match = re.match(r"^第([八九百一二三四五六七八九十零]+)回", header.strip())
    if not match:
        return fallback
    token = match.group(1)
    total = 0
    if "百" in token:
        left, _, rest = token.partition("百")
        total += (_CN_DIGITS.get(left, 1) if left else 1) * 100
        token = rest
    if "十" in token:
        left, _, rest = token.partition("十")
        left_clean = left.replace("零", "")
        total += (_CN_DIGITS.get(left_clean, 1) if left_clean else 1) * 10
        token = rest
    token = token.replace("零", "")
    if token:
        total += _CN_DIGITS.get(token[-1], 0)
    return total if total > 0 else fallback


def _media(url: str) -> StoryNodeMedia:
    return StoryNodeMedia(
        image_url=url,
        image_provider="builtin:nano-banana",
        image_status="ready",
        source_mode="builtin_asset",
    )


_CHAPTER_VISUAL_MAP: dict[int, tuple[str, str, list[str], tuple[str, str] | None]] = {
    # ch: (primary_scene_url, ambience_preset, focus_characters, optional_mid_chapter_beat(scene_url, label))
    81: ("/static/theater/scene-honglou-furong.jpg", "rain_night", ["贾宝玉", "林黛玉"], ("/static/theater/scene-honglou-ziling.jpg", "下段 · 紫菱洲迎春重离")),
    82: ("/static/theater/scene-honglou-yaolu.jpg", "rain_night", ["林黛玉", "贾宝玉"], ("/static/theater/scene-honglou-yihong.jpg", "下段 · 空庭院一令裁人")),
    83: ("/static/theater/scene-honglou-ledger.jpg", "teahouse_ember", ["王熙凤", "贾探春"], ("/static/theater/scene-honglou-xiaoxiang.jpg", "下段 · 锁芳园孤客闻秋")),
    84: ("/static/theater/scene-honglou-sunhouse.jpg", "teahouse_ember", ["贾迎春", "贾宝玉"], ("/static/theater/scene-honglou-ledger.jpg", "下段 · 检旧账强亲索银")),
    85: ("/static/theater/scene-honglou-midautumn.jpg", "river_fog", ["贾迎春", "贾惜春"], ("/static/theater/scene-honglou-ziling.jpg", "下段 · 封绣户画苑收春")),
    86: ("/static/theater/scene-honglou-ziling.jpg", "river_fog", ["薛宝钗", "香菱"], ("/static/theater/scene-honglou-yaolu.jpg", "下段 · 护病姝冷阁调养")),
    87: ("/static/theater/scene-honglou-xiaoxiang.jpg", "rain_night", ["香菱", "臻儿"], None),
    88: ("/static/theater/scene-honglou-sunhouse.jpg", "teahouse_ember", ["薛宝钗", "香菱"], ("/static/theater/scene-honglou-ziling.jpg", "下段 · 返莲邦诗魂辞尘")),
    89: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["贾母", "林黛玉"], ("/static/theater/scene-honglou-yaolu.jpg", "下段 · 闻暗许病客惊心")),
    90: ("/static/theater/scene-honglou-taixu.jpg", "river_fog", ["贾宝玉", "林黛玉"], None),
    91: ("/static/theater/scene-honglou-palace.jpg", "dawn_tension", ["贾元春", "贾政"], None),
    92: ("/static/theater/scene-honglou-ledger.jpg", "teahouse_ember", ["王熙凤", "贾探春"], None),
    93: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["贾政", "贾琏"], None),
    94: ("/static/theater/scene-honglou-nunnery.jpg", "river_fog", ["贾惜春", "贾母"], None),
    95: ("/static/theater/scene-honglou-mourning.jpg", "dawn_tension", ["贾母", "金鸳鸯"], None),
    96: ("/static/theater/scene-honglou-ledger.jpg", "teahouse_ember", ["王熙凤", "贾探春"], None),
    97: ("/static/theater/scene-honglou-raid.jpg", "rain_night", ["王熙凤", "贾宝玉"], None),
    98: ("/static/theater/scene-honglou-sunhouse.jpg", "rain_night", ["王熙凤", "贾琏"], None),
    99: ("/static/theater/scene-honglou-ruins.jpg", "river_fog", ["贾巧姐", "刘姥姥"], None),
    100: ("/static/theater/scene-honglou-harbor.jpg", "river_fog", ["贾探春", "侍书"], None),
    101: ("/static/theater/scene-honglou-yaolu.jpg", "rain_night", ["贾政", "林黛玉"], None),
    102: ("/static/theater/scene-honglou-xiaoxiang.jpg", "rain_night", ["林黛玉", "贾宝玉"], None),
    103: ("/static/theater/scene-honglou-furong.jpg", "rain_night", ["贾宝玉", "林黛玉"], None),
    104: ("/static/theater/scene-honglou-wedding.jpg", "teahouse_ember", ["薛宝钗", "贾宝玉"], None),
    105: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["薛宝钗", "贾宝玉"], None),
    106: ("/static/theater/scene-honglou-mourning.jpg", "river_fog", ["王熙凤", "贾巧姐"], None),
    107: ("/static/theater/scene-honglou-nunnery.jpg", "rain_night", ["妙玉", "刘姥姥"], None),
    108: ("/static/theater/scene-honglou-midautumn.jpg", "river_fog", ["史湘云", "贾宝玉"], None),
    109: ("/static/theater/scene-honglou-nunnery.jpg", "river_fog", ["贾惜春", "慧忍"], None),
    110: ("/static/theater/scene-honglou-ziling.jpg", "teahouse_ember", ["花袭人", "蒋玉菡"], None),
    111: ("/static/theater/scene-honglou-harbor.jpg", "river_fog", ["贾探春", "贾宝玉"], None),
    112: ("/static/theater/scene-honglou-wedding.jpg", "teahouse_ember", ["薛宝钗", "薛姨妈"], None),
    113: ("/static/theater/scene-honglou-palace.jpg", "dawn_tension", ["贾兰", "李纨"], None),
    114: ("/static/theater/scene-honglou-taixu.jpg", "river_fog", ["贾宝玉", "林黛玉"], None),
    115: ("/static/theater/scene-honglou-raid.jpg", "dawn_tension", ["贾宝玉", "薛宝钗"], None),
    116: ("/static/theater/scene-honglou-ruins.jpg", "river_fog", ["贾宝玉", "林黛玉"], ("/static/theater/scene-honglou-furong.jpg", "下段 · 临沁芳顽石辞花")),
    117: ("/static/theater/scene-honglou-taixu.jpg", "river_fog", ["贾宝玉", "林黛玉"], None),
    118: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["贾宝玉", "薛宝钗"], None),
    119: ("/static/theater/scene-honglou-mourning.jpg", "dawn_tension", ["贾政", "贾宝玉"], None),
    120: ("/static/theater/scene-honglou-snow.jpg", "dawn_tension", ["贾宝玉", "林黛玉"], None),
}


def _pick_scene_visual(chapter_num: int, title: str, text_head: str) -> tuple[str, str]:
    mapped = _CHAPTER_VISUAL_MAP.get(chapter_num)
    if mapped is not None:
        return mapped[0], mapped[1]
    blob = f"{title} {text_head[:260]}"
    if chapter_num >= 117 or any(k in blob for k in ("太虚", "幻门", "情榜", "警幻", "朱册", "入魇", "残册")):
        if chapter_num >= 119 or any(k in blob for k in ("青埂", "出户", "返青埂", "雪")):
            return "/static/theater/scene-honglou-snow.jpg", "dawn_tension"
        return "/static/theater/scene-honglou-taixu.jpg", "river_fog"
    if any(k in blob for k in ("芙蓉", "潇湘", "黛玉", "绛珠", "旧帕", "疏竹", "诗匣", "绝笔", "药炉", "莲乡", "莲邦", "沁芳")):
        return "/static/theater/scene-honglou-xiaoxiang.jpg", "rain_night"
    return "/static/theater/scene-honglou-yihong.jpg", "teahouse_ember"


def _summarize_chapter(text: str, couplet: str) -> str:
    paras = [p.strip() for p in re.split(r"\r?\n\s*\r?\n", text.strip()) if p.strip()]
    body = paras[1] if len(paras) > 1 else (paras[0] if paras else "")
    clean = re.sub(r"\s+", "", body)
    if len(clean) > 78:
        clean = clean[:77] + "…"
    return f"{couplet}。{clean}" if couplet and clean else (couplet or clean)


def _format_couplet(header: str) -> tuple[str, str]:
    cleaned = re.sub(r"\s+", " ", header.replace("\u3000", " ").strip())
    match = re.match(r"^(第[八九百一二三四五六七八九十零]+回)\s*(.*)$", cleaned)
    if not match:
        return cleaned, cleaned
    ch_label, rest = match.group(1), match.group(2).strip()
    couplet = re.sub(r"\s+", " · ", rest) if rest else ch_label
    return f"{ch_label} · {rest}" if rest else ch_label, couplet


def _relationships_for_chapter(ch: int) -> list[StoryRelationshipState]:
    if ch <= 88:
        return [
            StoryRelationshipState(character_name="林黛玉", trust=4, tension=4, mood="秋雨听竹，病骨含愁"),
            StoryRelationshipState(character_name="薛宝钗", trust=2, tension=2, mood="衡芜自持，明哲审势"),
            StoryRelationshipState(character_name="贾探春", trust=3, tension=4, mood="忧思家计，锐意补漏"),
            StoryRelationshipState(character_name="王熙凤", trust=1, tension=6, mood="强撑病躯，月例捉襟"),
        ]
    if ch <= 100:
        return [
            StoryRelationshipState(character_name="林黛玉", trust=4, tension=6, mood="暗闻婚议，心病日深"),
            StoryRelationshipState(character_name="薛宝钗", trust=3, tension=4, mood="恪守礼数，难违慈命"),
            StoryRelationshipState(character_name="贾探春", trust=4, tension=6, mood="外债压顶，将结远姻"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=8, mood="外库见底，风雨飘摇"),
        ]
    if ch <= 112:
        return [
            StoryRelationshipState(character_name="林黛玉", trust=5, tension=2, mood="泪尽归天，旧帕永存"),
            StoryRelationshipState(character_name="薛宝钗", trust=4, tension=4, mood="白屋全义，独守寒灯"),
            StoryRelationshipState(character_name="贾探春", trust=4, tension=3, mood="海天寄书，遥念残族"),
            StoryRelationshipState(character_name="王熙凤", trust=1, tension=3, mood="还乡知报，一病难起"),
        ]
    return [
        StoryRelationshipState(character_name="林黛玉", trust=5, tension=0, mood="情榜归位，诗魂长留"),
        StoryRelationshipState(character_name="薛宝钗", trust=4, tension=1, mood="金簪虽埋，终明痴顽"),
        StoryRelationshipState(character_name="贾探春", trust=5, tension=1, mood="远海安澜，书信犹温"),
        StoryRelationshipState(character_name="王熙凤", trust=2, tension=1, mood="尘缘散尽，荣辱皆空"),
    ]


@lru_cache(maxsize=1)
def _load_full_back40_chapters() -> tuple[tuple[int, str, str], ...]:
    """Parse all 40 chapters (Ch. 81–120, ~286k chars) from the bundled example volumes."""
    volume_files = [
        _HONGLOU_VOLUMES_DIR / "volume_81_100.md",
        _HONGLOU_VOLUMES_DIR / "volume_101_120.md",
    ]
    if not all(path.is_file() for path in volume_files):
        return ()

    chapters: list[tuple[int, str, str]] = []
    expected = 81
    for path in volume_files:
        raw = path.read_text(encoding="utf-8").lstrip("\ufeff")
        matches = list(_CHAPTER_HEADER_RE.finditer(raw))
        for idx, match in enumerate(matches):
            start = match.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
            header = match.group(1).strip()
            body = raw[start:end].strip()
            ch_num = _parse_cn_chapter_num(header, expected)
            chapters.append((ch_num, header, body))
            expected = ch_num + 1
    return tuple(chapters)


def _build_visual_bible() -> VisualBible:
    return VisualBible(
        art_style="古典东方电影诗意插画，大观园深秋潇湘疏雨、怡红夜灯与雪野苍茫，工笔意韵融合写实电影光影，细腻胶片颗粒，无文字水印",
        palette="黛青竹影、秋水残荷灰、宫灯琥珀金、绛红猩猩毡与雪原素白",
        lighting="秋雨绿窗微光、廊下纱灯暖影与苍茫雪夜天光，清冷典雅",
        camera_language="16:9 宽银幕古典影游镜头，以回廊、竹帘、月洞门构筑层次纵深",
        negative_prompt="文字, 字幕, 水印, 现代服饰, 廉价网游光效, 塑料质感, 多余手指",
        character_anchors=[
            CharacterVisualAnchor(
                name="贾宝玉",
                appearance="面若中秋之月、色如春晓之花的世家公子，眉宇间带着几分痴顽与深秋郁色，颈悬通灵宝玉",
                costume="绛红暗纹箭袖夹袍外罩石青貂褂，束发金玉小冠",
                color_accent="绛红与暖玉白",
                portrait_prompt="贾宝玉，古典世家少年公子，绛红暗纹夹袍配通灵宝玉，眉眼含愁立于秋灯竹影下，电影半身剧照",
                portrait_url="/static/theater/portrait-baoyu.jpg",
            ),
            CharacterVisualAnchor(
                name="林黛玉",
                appearance="两弯似蹙非蹙罥烟眉，一双似喜非喜含情目，神色清绝柔弱却自带风骨",
                costume="月白淡青缠枝暗纹素雅袄裙，披烟青轻纱披风",
                color_accent="月白与竹烟青",
                portrait_prompt="林黛玉，古典闺秀，罥烟眉含情目，月白淡青素雅袄裙立于潇湘馆秋雨竹窗前，电影半身剧照",
                portrait_url="/static/theater/portrait-daiyu.jpg",
            ),
            CharacterVisualAnchor(
                name="薛宝钗",
                appearance="唇不点而红、眉不画而翠的端庄闺秀，容止从容沉静，眼底藏着世故分寸",
                costume="淡藕荷素缎褙子配素净珍珠耳坠，领口微露金锁，手执团扇",
                color_accent="藕荷白与暗香金",
                portrait_prompt="薛宝钗，端庄古典世家闺秀，淡藕荷素缎褙子微露金锁，执团扇立于夜灯回廊下，电影半身剧照",
                portrait_url="/static/theater/portrait-baochai.jpg",
            ),
            CharacterVisualAnchor(
                name="王熙凤",
                appearance="一双丹凤三角眼、两弯柳叶吊梢眉，机敏明艳下藏着强撑家计的倦色",
                costume="大红织金暗纹缎褂配玄色貂领，翠玉步摇微晃",
                color_accent="绯红织金与玄墨",
                portrait_prompt="王熙凤，丹凤眼柳叶眉，大红织金缎褂配貂领，立于烛火账房屏风前，电影半身剧照",
                portrait_url="/static/theater/portrait-wangxifeng.jpg",
            ),
            CharacterVisualAnchor(
                name="贾探春",
                appearance="削肩细腰、顾盼神飞的三姑娘，眉目清明果敢，自带世家巾帼气度",
                costume="海棠红配暖象牙白绣纹比甲，腰悬青玉佩，手执卷轴",
                color_accent="海棠红与竹青",
                portrait_prompt="贾探春，俊眼修眉神采明决，海棠红象牙白绣缎袄立于秋竹回廊下，电影半身剧照",
                portrait_url="/static/theater/portrait-tanchun.jpg",
            ),
            CharacterVisualAnchor(
                name="贾迎春",
                appearance="肌肤微丰、温柔沉默的二姑娘，垂眸含愁，柔弱温婉令人怜惜",
                costume="淡青琥珀暗花素绫袄裙，发间簪累丝金凤钗",
                color_accent="淡青与秋叶金",
                portrait_prompt="贾迎春，温婉哀愁的古典世家闺秀，淡青琥珀素绫衣裙，立于秋风木廊下，电影半身剧照",
                portrait_url="/static/theater/portrait-yingchun.jpg",
            ),
        ],
    )


def _add_scene(
    tree: StoryTree,
    parent: StoryBranchNode,
    scene: Scene,
    key: str,
    label: str,
    flag: str,
) -> StoryBranchNode:
    ch = parent.chapter_number
    node_id = f"node_hl_interlude_{ch}" if key == "entry" else f"node_hl_tale_{ch}_{key}"
    image = f"/static/theater/scene-honglou-{scene.backdrop}.jpg"
    cast = scene.cast.split("、")
    body = scene.text.strip()
    excerpt = body.splitlines()[0]
    if len(excerpt) > 76:
        excerpt = excerpt[:75] + "…"
    kind = "外篇结局" if scene.tier else "因果插幕" if key == "entry" else "外篇"
    choice = StoryChoiceOption(
        id=f"hl_tale_{ch}_{key}",
        title=scene.action,
        tone_tag=f"{label} · {kind}",
        character_focus=cast,
        hook_excerpt=excerpt,
        consequences=["读完可回到全本，也可继续外篇"] if key == "entry" else [],
        preview_image_url=image,
        grants_flags=[flag] if key == "entry" else [],
        child_node_ids=[node_id],
    )
    if key == "entry":
        parent.choices.insert(1, choice)
    else:
        parent.choices.append(choice)
    ending = None
    if scene.tier:
        ending = StoryEndingInfo(
            ending_code=f"hl_ending_{ch}_{key}",
            title=scene.title,
            tier=scene.tier,
            epilogue=scene.epilogue,
            unlock_summary=f"第 {ch} 回 · {label} · {scene.action}",
        )
    node = StoryBranchNode(
        node_id=node_id,
        parent_id=parent.node_id,
        choice_id=choice.id,
        choice_title=choice.title,
        chapter_number=ch,
        title=scene.title,
        chapter_subtitle=f"第 {ch} 回外篇 · {label}",
        branch_label=choice.tone_tag,
        text=f"第{ch}回外篇　{scene.title}\n\n{body}",
        summary=excerpt,
        media=_media(image),
        ambience_preset=parent.ambience_preset,
        beats=[
            StoryVisualBeat(
                beat_id=f"{node_id}_b1",
                label=label,
                focus_characters=cast,
                media=_media(image),
                end_paragraph=len(body.splitlines()),
            )
        ],
        grants_flags=[flag],
        clues=parent.clues,
        relationships=[r for r in parent.relationships if r.character_name in cast],
        ending=ending,
        source_run_id=parent.source_run_id,
    )
    tree.nodes[node_id] = node
    return node


def _tale_endings() -> list[StoryEndingVariant]:
    return [
        StoryEndingVariant(
            ending_code=f"hl_ending_book_{lead}",
            title=title,
            tier="good",
            required_flags=[f"hl_flag_tale_{lead}"],
            counted_flags=[f"hl_flag_tale_{chapter}" for chapter in others],
            min_flags=2,
            unlock_summary=f"读第 {lead} 回外篇，并在第 {'、'.join(map(str, others))} 回中另读至少两篇",
            epilogue=epilogue,
        )
        for (lead, *others), title, epilogue in FINALES
    ]


def expand_honglou_tree(tree: StoryTree) -> bool:
    """Add the side stories to a new or saved 44-scene edition, retaining custom nodes and edits."""
    if "node_hl_interlude_81" in tree.nodes:
        return apply_honglou_art(tree)
    tales = {**GARDEN, **FALL, **FAREWELL, **SURVIVORS, **STONE}
    finale = tree.nodes["node_hl_ch120"]
    for variant in finale.ending_variants:
        if variant.ending_code == "hl_ending_grand_harmony":
            variant.counted_flags = [f.flag_id for f in tree.fate_flags if f.source_chapter in PIVOTS]
            variant.unlock_summary = "第 84、89、102、105 回的四处关键改命中至少达成三处"
    for ch, tale in tales.items():
        parent = tree.nodes["root" if ch == 81 else f"node_hl_ch{ch}"]
        following = tree.nodes[f"node_hl_ch{ch + 1}"]
        flag = f"hl_flag_tale_{ch}"
        tree.fate_flags.append(
            StoryFateFlagDef(
                flag_id=flag,
                label=tale.label,
                source_node_id=parent.node_id,
                source_chapter=ch,
                summary=f"{tale.entry.action}，第 {tale.echo_chapter} 回可见后文。",
            )
        )
        tree.nodes[f"node_hl_ch{tale.echo_chapter}"].butterfly_echoes.append(
            StoryButterflyEcho(
                flag_id=flag,
                title=f"第 {ch} 回 · {tale.label}",
                note=tale.echo,
            )
        )
        for choice in parent.choices:
            if following.node_id in choice.child_node_ids:
                choice.clears_flags.append(flag)
        entry = _add_scene(tree, parent, tale.entry, "entry", tale.label, flag)
        entry.converges_to_node_id = following.node_id
        entry.consequence_notices = [f"记下「{tale.label}」· 第 {tale.echo_chapter} 回有回声"]
        entry.choices.append(
            StoryChoiceOption(
                id=f"hl_rejoin_after_{ch}",
                title=f"回到全本 · {following.title}",
                tone_tag=f"留住因果 · {tale.label}",
                hook_excerpt=following.summary,
                preview_image_url=following.media.image_url,
                consequences=[f"第 {tale.echo_chapter} 回再见「{tale.label}」"],
                child_node_ids=[following.node_id],
            )
        )
        branch = _add_scene(tree, entry, tale.continuation, "path", tale.label, flag)
        if tale.left and tale.right:
            _add_scene(tree, branch, tale.left, "a", tale.label, flag)
            _add_scene(tree, branch, tale.right, "b", tale.label, flag)

    for ch, (start, first, middle, left, right) in PIVOTS.items():
        entry = tree.nodes[f"node_hl_interlude_{ch}"]
        flag = entry.grants_flags[0]
        label = next(f.label.split(" · ")[0] for f in tree.fate_flags if f.flag_id == flag)
        entry.clues = tree.nodes[f"node_hl_ch{ch}"].clues
        for choice in entry.choices:
            if entry.converges_to_node_id in choice.child_node_ids:
                choice.title = f"翻回全本 · 续读第 {ch + 1} 回"
                choice.hook_excerpt = (
                    f"全本仍照原卷叙写。「{label}」另记一册，至第一百二十回再看这一笔如何收场。"
                )
        branch = _add_scene(tree, entry, start, "path", label, flag)
        _add_scene(tree, branch, first, "a", label, flag)
        fork = _add_scene(tree, branch, middle, "fork", label, flag)
        _add_scene(tree, fork, left, "b", label, flag)
        _add_scene(tree, fork, right, "c", label, flag)

    tree.fate_flags.sort(key=lambda f: f.source_chapter)
    for ending in _tale_endings():
        finale.ending_variants.append(ending)
        for definition in tree.fate_flags:
            if definition.flag_id in ending.required_flags + ending.counted_flags:
                definition.summary += f"〔{ending.title.split(' · ')[0]}〕{ending.unlock_summary}。"
    finale.branch_label = f"返青埂顽石完劫 · {1 + len(finale.ending_variants)} 重动态结局"
    if finale.ending:
        finale.ending.unlock_summary = "读到第一百二十回，未触发另册结局"
    apply_honglou_art(tree)
    return True


def build_honglou_complete_tree(
    *,
    tree_id: str,
    source_filename: str = "",
    source_text: str = "",
    source_run_id: str = "",
) -> StoryTree:
    """Build the independent continuation and its interactive side stories."""
    work_title = "红楼梦·后四十回全本"
    visual_bible = _build_visual_bible()
    chapters = _load_full_back40_chapters()

    # Clues unlocked progressively along the 40-chapter canon journey
    milestone_clues: dict[int, StoryClueItem] = {
        81: StoryClueItem(
            clue_id="hl_clue_furong_elegy",
            name="《芙蓉女儿诔》改稿",
            category="物证",
            summary="宝玉与黛玉于芙蓉花前斟酌改定「茜纱窗下，我本无缘；黄土垄中，卿何薄命」，一语成谶。",
            acquired_at_node="root",
            is_key=True,
        ),
        84: StoryClueItem(
            clue_id="hl_clue_blood_letter",
            name="迎春血书与孙家旧账",
            category="物证",
            summary="二姑娘暗寄血书求救，孙绍祖借五千两虚契步步紧逼，成为荣府倾颓的第一道裂痕。",
            acquired_at_node="node_hl_ch84",
            is_key=True,
        ),
        89: StoryClueItem(
            clue_id="hl_clue_marriage_whisper",
            name="慈闱暗许「金玉」风声",
            category="人物",
            summary="长辈暗议金玉良缘，病中黛玉闻声惊心，木石前盟自此步入险境。",
            acquired_at_node="node_hl_ch89",
            is_key=True,
        ),
        91: StoryClueItem(
            clue_id="hl_clue_palace_bell",
            name="元妃薨逝与省札断恩",
            category="隐秘",
            summary="宫钟沉沉、省札顿断，贾府失去最大靠山，外债与官案随即接踵而至。",
            acquired_at_node="node_hl_ch91",
            is_key=True,
        ),
        97: StoryClueItem(
            clue_id="hl_clue_sealed_vault",
            name="官差封外库抄检牍",
            category="物证",
            summary="外库贴封、豪奴星散，宁荣二府烈火烹油之势彻底崩塌。",
            acquired_at_node="node_hl_ch97",
            is_key=True,
        ),
        102: StoryClueItem(
            clue_id="hl_clue_handkerchief",
            name="还旧帕二尺诗绢",
            category="物证",
            summary="绛珠完泪，黛玉封存诗匣、归还旧帕，留下此生最痛的诀别信物。",
            acquired_at_node="node_hl_ch102",
            is_key=True,
        ),
        114: StoryClueItem(
            clue_id="hl_clue_qingbang",
            name="太虚情榜与朱册判词",
            category="暗号",
            summary="群芳归位、空殿闻歌，警幻点化尘世繁华终归大荒之理。",
            acquired_at_node="node_hl_ch114",
            is_key=True,
        ),
        119: StoryClueItem(
            clue_id="hl_clue_jade_box",
            name="留玉匣与严父真辞",
            category="物证",
            summary="宝玉留匣出户、拜别严父，了却尘缘，重返青埂峰下。",
            acquired_at_node="node_hl_ch119",
            is_key=True,
        ),
    }

    # 4 tree-level butterfly-effect fate flags that accumulate across the 40-chapter journey
    # and dynamically reshape the Chapter 120 grand finale.
    fate_flags: list[StoryFateFlagDef] = [
        StoryFateFlagDef(
            flag_id="hl_flag_saved_yingchun",
            label="迎春脱劫 · 荣府断尾",
            summary="第八十四回携癸丑年虚契请北静王斡旋，救迎春和离归园并提前清查外债。",
            source_node_id="node_hl_ch84",
            source_chapter=84,
        ),
        StoryFateFlagDef(
            flag_id="hl_flag_mushi_vow",
            label="木石明盟 · 暗备归舟",
            summary="第八十九回闻听婚盟风声时当面自明心志，携旧诗帕托探春暗备南下商船。",
            source_node_id="node_hl_ch89",
            source_chapter=89,
        ),
        StoryFateFlagDef(
            flag_id="hl_flag_kept_handkerchief",
            label="绛珠留春 · 潇湘续灯",
            summary="第一百零二回还帕诀别前夜破礼法冲入潇湘馆，拦下旧帕稳住黛玉一线生机。",
            source_node_id="node_hl_ch102",
            source_chapter=102,
        ),
        StoryFateFlagDef(
            flag_id="hl_flag_return_hearth",
            label="寒渡归灯 · 白屋守岁",
            summary="第一百零五回感念宝钗白屋支户之义，收起绝尘之念，许下红尘守灯之约。",
            source_node_id="node_hl_ch105",
            source_chapter=105,
        ),
    ]

    # Downstream butterfly-effect echoes displayed when the player carries matching fate flags
    chapter_echoes: dict[int, list[StoryButterflyEcho]] = {
        85: [
            StoryButterflyEcho(
                flag_id="hl_flag_saved_yingchun",
                title="蝴蝶效应 · 迎春脱劫",
                note="因你在第八十四回携虚契请北静王斡旋，孙府来人虽仍口出恶言，紫菱洲却已暗得王府递话，二姑娘生机未绝。",
            )
        ],
        90: [
            StoryButterflyEcho(
                flag_id="hl_flag_mushi_vow",
                title="蝴蝶效应 · 木石明盟",
                note="前夜你在潇湘馆立下明誓并托探春暗备南舟，黛玉枕畔重新藏好旧诗帕，病中竟添了几分盼头。",
            )
        ],
        97: [
            StoryButterflyEcho(
                flag_id="hl_flag_saved_yingchun",
                title="蝴蝶效应 · 荣府断尾",
                note="官差查封外库之际，因第八十四回探春已早清癸丑年军马虚账并上折自陈，此番风波虽削去繁华，内宅却暗留了一线元气。",
            )
        ],
        103: [
            StoryButterflyEcho(
                flag_id="hl_flag_kept_handkerchief",
                title="蝴蝶效应 · 绛珠留春",
                note="因前夜你闯入潇湘馆拦下旧帕并请老太医连夜施方，诗匣未烬，紫鹃暗报林姑娘昨夜脉象竟稳住了半分。",
            )
        ],
        106: [
            StoryButterflyEcho(
                flag_id="hl_flag_return_hearth",
                title="蝴蝶效应 · 寒渡归灯",
                note="你未在残烛前决绝弃去玉匣，白屋案头那一盏青灯正静静为你留着人间余温。",
            )
        ],
        116: [
            StoryButterflyEcho(
                flag_id="hl_flag_saved_yingchun",
                title="因果汇聚 · 残园犹存薪火",
                note="大观园冬雪虽深，但因你当年救下迎春、早清外债，旧宅书卷与半数薄田犹在，终局已悄然松动。",
            ),
            StoryButterflyEcho(
                flag_id="hl_flag_mushi_vow",
                title="因果汇聚 · 姑苏归舟未忘",
                note="探春托人捎来的江南旧宅契纸仍贴身收着，木石前盟的一缕生机正指向第一百二十回的改命终局。",
            ),
            StoryButterflyEcho(
                flag_id="hl_flag_kept_handkerchief",
                title="因果汇聚 · 潇湘灯影长明",
                note="那方被你亲手拦下的二尺旧诗绢帕，正在悄悄改写顽石最后的归宿。",
            ),
            StoryButterflyEcho(
                flag_id="hl_flag_return_hearth",
                title="因果汇聚 · 红尘灯火可亲",
                note="寒夜里想起白屋守岁的宝钗，顽石心中已不再只剩大荒冷雪。",
            ),
        ],
    }

    # 4 playable Butterfly-Effect Convergence Interludes attached to iconic chapters.
    # Instead of prematurely ending the 40-chapter novel, each interlude records a Fate Flag
    # and converges smoothly back into the next chapter, reshaping the Chapter 120 grand finale.
    crossroad_flag_map: dict[int, str] = {
        84: "hl_flag_saved_yingchun",
        89: "hl_flag_mushi_vow",
        102: "hl_flag_kept_handkerchief",
        105: "hl_flag_return_hearth",
    }

    alt_branches: dict[int, tuple[StoryChoiceOption, StoryBranchNode]] = {
        84: (
            StoryChoiceOption(
                id="hl_alt_choice_save_yingchun",
                title="✦ 改写因果 · 携旧账密访北静王，救迎春和离归园",
                tone_tag="蝴蝶效应插幕 · 迎春脱劫",
                emotional_direction="不坐视二姐姐沉沦狼穴，连夜偕探春、宝钗核对癸丑年虚契，请北静王斡旋清账断尾。",
                character_focus=["贾宝玉", "贾探春", "贾迎春"],
                hook_excerpt="若在第八十四回便趁势斩断外债毒瘤、暗请北静王斡旋救回迎春，这道因果将一路改写至第一百二十回大结局……",
                consequences=[
                    "写入命运因果【迎春脱劫 · 荣府断尾】（影响第 120 回最终结局）",
                    "可接读第八十五回，或随迎春讨回妆奁",
                ],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                grants_flags=["hl_flag_saved_yingchun"],
                child_node_ids=["node_hl_interlude_84"],
            ),
            StoryBranchNode(
                node_id="node_hl_interlude_84",
                parent_id="node_hl_ch84",
                choice_id="hl_alt_choice_save_yingchun",
                choice_title="✦ 改写因果 · 携旧账密访北静王，救迎春和离归园",
                chapter_number=84,
                title="因果插幕 · 探春擎天清旧债，迎春暗契脱狼穴",
                chapter_subtitle="命运改写插幕（第 84 → 85 回）· 写入因果【迎春脱劫】",
                branch_label="✦ 因果插幕 · 迎春脱劫",
                status="completed",
                text=(
                    "因果插幕 探春擎天清旧债 迎春暗契脱狼穴\n\n"
                    "读罢迎春血书那夜，宝玉没有再躲回怡红院落泪，而是连夜携着那封染泪残笺敲开了秋爽斋的门。探春与宝钗灯下细检库房癸丑年旧档，果然查出孙绍祖当年那张五千两借据原系大同军马草料虚账，且外头放债暗线已有御史台风声。\n\n"
                    "次日五更，宝玉怀揣真契抄本与平儿暗送的亏空明细，孤身叩开北静王府角门。水溶展卷长叹：「荣宁诸君之中，竟是三姑娘与宝玉先见此劫！既如此，本王替你们递一道暗折，先把孙家那张假契按住。」\n\n"
                    "三日后，北静王府长史亲持涂改假契抄本入孙府问话，孙绍祖汗流浃背，不敢再肆意磋磨迎春；探春亦趁势劝动贾政暗中清理几处最险的放债暗账，将荣府原本注定全军覆没的暗火悄然压下三分。\n\n"
                    "凤姐听见孙家肯放人，忙叫套车。宝玉追了出来，摊开手，掌心里还是那颗白棋子。王嬷嬷只当他又犯了痴病，因问道：“这一回叫我带什么话？”宝玉道：“她认得的。”"
                ),
                summary="在第八十四回携虚契密访北静王、助探春提前清账并保住迎春生机；写入因果【迎春脱劫】后回归第八十五回。",
                media=_media("/static/theater/scene-honglou-ziling.jpg"),
                ambience_preset="dawn_tension",
                consequence_notices=[
                    "✦ 已写入命运因果：迎春脱劫 · 荣府断尾",
                    "后续关键回次与第 120 回最终结局将受此因果影响",
                ],
                grants_flags=["hl_flag_saved_yingchun"],
                converges_to_node_id="node_hl_ch85",
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=2, mood="闻二姐姐脱险，稍安惊心"),
                    StoryRelationshipState(character_name="薛宝钗", trust=5, tension=1, mood="同心核账，钦佩明断"),
                    StoryRelationshipState(character_name="贾探春", trust=5, tension=1, mood="壮士断腕，暗留生机"),
                    StoryRelationshipState(character_name="贾迎春", trust=5, tension=2, mood="绝处逢生，泪谢兄妹"),
                ],
                clues=[milestone_clues[81], milestone_clues[84]],
                beats=[
                    StoryVisualBeat(
                        beat_id="hl_int84_b1",
                        label="秋爽斋夜核旧账 · 叩开北静王府",
                        start_paragraph=0,
                        camera_note="灯下核对癸丑年虚契，紫菱洲暗迎生机",
                        focus_characters=["贾探春", "贾宝玉"],
                        media=_media("/static/theater/scene-honglou-ziling.jpg"),
                    )
                ],
                choices=[
                    StoryChoiceOption(
                        id="hl_rejoin_after_84",
                        title="顺承此因果 · 继续第八十五回 →",
                        tone_tag="回归主线 · 携带因果【迎春脱劫】",
                        emotional_direction="带着已埋下的救妹清账因果，继续推进后四十回正文。",
                        character_focus=["贾宝玉", "贾探春"],
                        hook_excerpt="命运的齿轮已悄然偏转，继续进入第八十五回，静待蝴蝶效应在后文与终局显现。",
                        consequences=["保留因果【迎春脱劫】", "进入第八十五回完整正文"],
                        preview_image_url="/static/theater/scene-honglou-midautumn.jpg",
                        child_node_ids=["node_hl_ch85"],
                    )
                ],
            ),
        ),
        89: (
            StoryChoiceOption(
                id="hl_alt_choice_south_escape",
                title="✦ 改写因果 · 赴潇湘自明木石心志，托探春暗备南归舟",
                tone_tag="蝴蝶效应插幕 · 木石明盟",
                emotional_direction="闻听慈闱暗许婚盟，不等误会酿成绝症，亲携旧题诗绢帕赴潇湘明誓，并托探春暗留江南退路。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="若在第八十九回风声初漏时便把心里话明明白白告诉林妹妹，并为她留好南归姑苏的后路……",
                consequences=[
                    "写入命运因果【木石明盟 · 暗备归舟】（影响第 120 回最终结局）",
                    "可接读第九十回，或让黛玉自己定下归期",
                ],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                grants_flags=["hl_flag_mushi_vow"],
                child_node_ids=["node_hl_interlude_89"],
            ),
            StoryBranchNode(
                node_id="node_hl_interlude_89",
                parent_id="node_hl_ch89",
                choice_id="hl_alt_choice_south_escape",
                choice_title="✦ 改写因果 · 赴潇湘自明木石心志，托探春暗备南归舟",
                chapter_number=89,
                title="因果插幕 · 潇湘夜誓明木石，通州暗契备归舟",
                chapter_subtitle="命运改写插幕（第 89 → 90 回）· 写入因果【木石明盟】",
                branch_label="✦ 因果插幕 · 木石明盟",
                status="completed",
                text=(
                    "因果插幕 潇湘夜誓明木石 通州暗契备归舟\n\n"
                    "听见暖阁暗议婚盟那夜，宝玉没有再傻傻瞒着。他冒雨径赴潇湘馆，折下窗瓶青竹一分为二，又捧出那方二尺旧题诗绢帕，当着紫鹃的面郑重对黛玉道：「府里近来风声虽乱，可我心里除了妹妹再无旁人。妹妹千万别胡思乱想伤了身子！」\n\n"
                    "黛玉先是一怔，旋即泪珠滚落，却不是往日的绝望冷泪，低声嗔道：「你只管说得好听，真到长辈发话那日，你又拿什么去争？」\n\n"
                    "宝玉从袖中取出一纸印着姑苏旧宅地界的文契——原是他早托探春借南下商号暗中核清的林家旧产与一艘随时可启航的运河商船凭证。「若真到了容不下咱们的那一天，我便弃了这身富贵浮名，陪妹妹南归姑苏养病。这一遭，绝不叫你孤零零一个人咽泪！」\n\n"
                    "窗外雨打湘竹，紫鹃见那契纸一角叫雨沾湿了，忙接过来，压在灯罩底下。黛玉只顾同宝玉说话，一双眼睛却时时往灯底下溜。"
                ),
                summary="第八十九回宝玉冒雨赴潇湘馆自明木石心志并暗备姑苏退路；写入因果【木石明盟】后回归第九十回。",
                media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
                ambience_preset="rain_night",
                consequence_notices=[
                    "✦ 已写入命运因果：木石明盟 · 暗备归舟",
                    "后续关键回次与第 120 回最终结局将受此因果影响",
                ],
                grants_flags=["hl_flag_mushi_vow"],
                converges_to_node_id="node_hl_ch90",
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=1, mood="得闻明誓，病中生望"),
                    StoryRelationshipState(character_name="薛宝钗", trust=4, tension=2, mood="微察其志，默然体谅"),
                    StoryRelationshipState(character_name="贾探春", trust=5, tension=1, mood="暗备南舟，义气相助"),
                    StoryRelationshipState(character_name="王熙凤", trust=2, tension=4, mood="机关难料，暗自惊心"),
                ],
                clues=[milestone_clues[81], milestone_clues[84], milestone_clues[89]],
                beats=[
                    StoryVisualBeat(
                        beat_id="hl_int89_b1",
                        label="潇湘雨夜明誓 · 暗藏姑苏归舟契",
                        start_paragraph=0,
                        camera_note="潇湘馆孤灯雨夜，二人执帕明心",
                        focus_characters=["林黛玉", "贾宝玉"],
                        media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
                    )
                ],
                choices=[
                    StoryChoiceOption(
                        id="hl_rejoin_after_89",
                        title="顺承此因果 · 继续第九十回 →",
                        tone_tag="回归主线 · 携带因果【木石明盟】",
                        emotional_direction="怀揣潇湘夜誓与江南归舟暗契，继续推进后四十回正文。",
                        character_focus=["贾宝玉", "林黛玉"],
                        hook_excerpt="潇湘馆药火未冷，继续进入第九十回，看这份木石明盟如何在后文暗中改写终局。",
                        consequences=["保留因果【木石明盟】", "进入第九十回完整正文"],
                        preview_image_url="/static/theater/scene-honglou-yaolu.jpg",
                        child_node_ids=["node_hl_ch90"],
                    )
                ],
            ),
        ),
        102: (
            StoryChoiceOption(
                id="hl_alt_choice_keep_daiyu",
                title="✦ 改写因果 · 破礼法冲入潇湘馆，拦下旧帕请医续命",
                tone_tag="蝴蝶效应插幕 · 绛珠留春",
                emotional_direction="在第一百零二回黛玉还帕泪尽前夕破开层层阻拦，亲赴潇湘馆拦下旧帕并延请良医连夜施方。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="若那夜宝玉不再被礼法与病魇困住，硬生生撞开潇湘馆的门，接住她递来的那方旧帕……",
                consequences=[
                    "写入命运因果【绛珠留春 · 潇湘续灯】（影响第 120 回最终结局）",
                    "可接读第一百零三回，或留下听黛玉说完昨夜的话",
                ],
                preview_image_url="/static/theater/scene-honglou-yaolu.jpg",
                grants_flags=["hl_flag_kept_handkerchief"],
                child_node_ids=["node_hl_interlude_102"],
            ),
            StoryBranchNode(
                node_id="node_hl_interlude_102",
                parent_id="node_hl_ch102",
                choice_id="hl_alt_choice_keep_daiyu",
                choice_title="✦ 改写因果 · 破礼法冲入潇湘馆，拦下旧帕请医续命",
                chapter_number=102,
                title="因果插幕 · 破礼法闯潇湘馆，拦旧帕续绛珠春",
                chapter_subtitle="命运改写插幕（第 102 → 103 回）· 写入因果【绛珠留春】",
                branch_label="✦ 因果插幕 · 绛珠留春",
                status="completed",
                text=(
                    "因果插幕 破礼法闯潇湘馆 拦旧帕续绛珠春\n\n"
                    "听说紫鹃送还那方旧题诗绢帕，宝玉如大梦初醒，甩开拦在廊下的婆子丫鬟，顶着彻骨寒风直闯潇湘馆。推开雕花木门时，黛玉正靠在孤灯下喘息，面前的青竹诗匣才刚刚合上。\n\n"
                    "「妹妹，这帕子我不要你还！」宝玉扑到榻前，将她冰凉的手紧紧捂在掌心，眼泪滚落在月白衾被上，「什么金玉良缘、什么富贵门第，如今荣府都已抄得干干净净，还有什么礼法能拦着我守在你身边？你若不肯活，我便带着这块顽石一起化作灰尘！」\n\n"
                    "黛玉怔怔望着他，原本已熄了一半的眼神竟缓缓重新聚起微光。紫鹃连忙端来温热的参汤，连声唤人去请城中善治肺疾的老太医；宝钗闻讯赶来，竟也二话不说取出薛家珍藏多年的老山参相助。\n\n"
                    "一时人散了，紫鹃剪了灯花，才发觉两个人的手还攥在一处。欲待替他两个分开，黛玉却朝她摇了摇头，低声道：“我还有句话没说完呢。”"
                ),
                summary="第一百零二回宝玉冲破阻拦守住黛玉、拦下旧帕并延医稳住病势；写入因果【绛珠留春】后回归第一百零三回。",
                media=_media("/static/theater/scene-honglou-yaolu.jpg"),
                ambience_preset="rain_night",
                consequence_notices=[
                    "✦ 已写入命运因果：绛珠留春 · 潇湘续灯",
                    "后续关键回次与第 120 回最终结局将受此因果影响",
                ],
                grants_flags=["hl_flag_kept_handkerchief"],
                converges_to_node_id="node_hl_ch103",
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=1, mood="诗匣未烬，残灯续命"),
                    StoryRelationshipState(character_name="薛宝钗", trust=5, tension=1, mood="赠参相助，大度成全"),
                    StoryRelationshipState(character_name="贾探春", trust=5, tension=1, mood="远海闻讯，倍感宽慰"),
                    StoryRelationshipState(character_name="王熙凤", trust=2, tension=2, mood="世事看淡，无复争竞"),
                ],
                clues=[milestone_clues[81], milestone_clues[89], milestone_clues[102]],
                beats=[
                    StoryVisualBeat(
                        beat_id="hl_int102_b1",
                        label="寒夜闯潇湘 · 拦下旧帕续残灯",
                        start_paragraph=0,
                        camera_note="药炉复燃、旧帕归掌，潇湘馆守住一线生机",
                        focus_characters=["林黛玉", "贾宝玉"],
                        media=_media("/static/theater/scene-honglou-yaolu.jpg"),
                    )
                ],
                choices=[
                    StoryChoiceOption(
                        id="hl_rejoin_after_102",
                        title="顺承此因果 · 继续第一百零三回 →",
                        tone_tag="回归主线 · 携带因果【绛珠留春】",
                        emotional_direction="守住潇湘馆一线生机，继续推进后四十回正文直至终局。",
                        character_focus=["贾宝玉", "林黛玉"],
                        hook_excerpt="诗匣未烬、灯火犹明，继续进入第一百零三回，见证这份因果如何改写终局。",
                        consequences=["保留因果【绛珠留春】", "进入第一百零三回完整正文"],
                        preview_image_url="/static/theater/scene-honglou-mourning.jpg",
                        child_node_ids=["node_hl_ch103"],
                    )
                ],
            ),
        ),
        105: (
            StoryChoiceOption(
                id="hl_alt_choice_stay_baochai",
                title="✦ 改写因果 · 熄焚烛念及宝钗全义，许下红尘守灯之约",
                tone_tag="蝴蝶效应插幕 · 寒渡归灯",
                emotional_direction="不焚喜烛绝尘而去，感念宝钗白屋承冷、扶危支户之义，收起出尘执念许下人间相守之约。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="若顽石终究放不下眼前这位素衣守灯的贤妻，收起绝尘归隐之念……",
                consequences=[
                    "写入命运因果【寒渡归灯 · 白屋守岁】（影响第 120 回最终结局）",
                    "可接读第一百零六回，或与宝钗商量一笔扇子生意",
                ],
                preview_image_url="/static/theater/scene-honglou-wedding.jpg",
                grants_flags=["hl_flag_return_hearth"],
                child_node_ids=["node_hl_interlude_105"],
            ),
            StoryBranchNode(
                node_id="node_hl_interlude_105",
                parent_id="node_hl_ch105",
                choice_id="hl_alt_choice_stay_baochai",
                choice_title="✦ 改写因果 · 熄焚烛念及宝钗全义，许下红尘守灯之约",
                chapter_number=105,
                title="因果插幕 · 熄残烛念贤妻义，许寒灯守白屋岁",
                chapter_subtitle="命运改写插幕（第 105 → 106 回）· 写入因果【寒渡归灯】",
                branch_label="✦ 因果插幕 · 寒渡归灯",
                status="completed",
                text=(
                    "因果插幕 熄残烛念贤妻义 许寒灯守白屋岁\n\n"
                    "喜烛将燃尽时，宝玉望着案前正在灯下替自己补缀旧袄的宝钗——往日衡芜苑里那个从容雍容的大家闺秀，如今为了撑持这座抄后空屋，十指已生了细细的冻疮，却从未在他面前吐过半个怨字。\n\n"
                    "宝玉忽然放下手中意欲弃去的玉匣，轻轻替她披上一件半旧棉氅，低声道：「林妹妹的恩情，我一辈子刻在骨头里；可你既陪我熬过这白屋寒冬，我若拍拍袖子躲进大荒，倒真成了薄情负义的顽石。」\n\n"
                    "宝钗手里的针线微微一停，泪珠终于无声滴在素缎上，半晌才轻声笑道：「难得你肯说一句人间的实在话。茶快凉了，趁热喝罢。」\n\n"
                    "宝玉将玉重新系在颈上，见她又要拈针，便道：“你吃茶，我来。”宝钗笑道：“方才那一大篇话，我且收着，只先瞧瞧你这两个字。”"
                ),
                summary="第一百零五回宝玉感念宝钗白屋承冷之义，放下出尘执念；写入因果【寒渡归灯】后回归第一百零六回。",
                media=_media("/static/theater/scene-honglou-wedding.jpg"),
                ambience_preset="teahouse_ember",
                consequence_notices=[
                    "✦ 已写入命运因果：寒渡归灯 · 白屋守岁",
                    "后续关键回次与第 120 回最终结局将受此因果影响",
                ],
                grants_flags=["hl_flag_return_hearth"],
                converges_to_node_id="node_hl_ch106",
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=1, mood="深情长铭，心灯不灭"),
                    StoryRelationshipState(character_name="薛宝钗", trust=5, tension=0, mood="相濡以沫，寒灯相守"),
                    StoryRelationshipState(character_name="贾探春", trust=4, tension=1, mood="闻兄担当，倍感欣慰"),
                    StoryRelationshipState(character_name="王熙凤", trust=2, tension=1, mood="往事如烟，各安天命"),
                ],
                clues=[milestone_clues[81], milestone_clues[102]],
                beats=[
                    StoryVisualBeat(
                        beat_id="hl_int105_b1",
                        label="白屋残烛 · 顽石许下守灯之约",
                        start_paragraph=0,
                        camera_note="寒夜素室红烛微明，宝玉替宝钗披氅明志",
                        focus_characters=["薛宝钗", "贾宝玉"],
                        media=_media("/static/theater/scene-honglou-wedding.jpg"),
                    )
                ],
                choices=[
                    StoryChoiceOption(
                        id="hl_rejoin_after_105",
                        title="顺承此因果 · 继续第一百零六回 →",
                        tone_tag="回归主线 · 携带因果【寒渡归灯】",
                        emotional_direction="带着守护人间烟火的承诺，继续推进至第一百二十回大结局。",
                        character_focus=["贾宝玉", "薛宝钗"],
                        hook_excerpt="寒灯已点亮，继续进入第一百零六回，直至第一百二十回见证你的最终结局。",
                        consequences=["保留因果【寒渡归灯】", "进入第一百零六回完整正文"],
                        preview_image_url="/static/theater/scene-honglou-nunnery.jpg",
                        child_node_ids=["node_hl_ch106"],
                    )
                ],
            ),
        ),
    }

    if not chapters:
        # Safety fallback if bundled volumes are missing
        fallback_node = StoryBranchNode(
            node_id="root",
            parent_id=None,
            chapter_number=81,
            title="第八十一回 · 悼芙蓉痴情再病 归紫菱弱女重离",
            chapter_subtitle="承接《红楼梦》第八十回末断点",
            branch_label="后四十回正史",
            status="root",
            text=source_text.strip() or "第八十一回\n\n话说宝玉自晴雯夭亡，终日恍恍惚惚，独赴芙蓉花畔凭吊。",
            summary="承接《红楼梦》第八十回末原著断点。",
            media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
            ambience_preset="rain_night",
            relationships=_relationships_for_chapter(81),
            clues=[milestone_clues[81]],
        )
        return StoryTree(
            tree_id=tree_id,
            work_title=work_title,
            source_filename=source_filename,
            root_node_id="root",
            active_node_id="root",
            visual_bible=visual_bible,
            nodes={"root": fallback_node},
        )

    nodes: dict[str, StoryBranchNode] = {}
    accumulated_clues: list[StoryClueItem] = []

    for idx, (ch_num, header, body) in enumerate(chapters):
        node_id = "root" if idx == 0 else f"node_hl_ch{ch_num}"
        parent_id = None if idx == 0 else ("root" if idx == 1 else f"node_hl_ch{chapters[idx - 1][0]}")
        formatted_title, couplet = _format_couplet(header)
        scene_url, ambience = _pick_scene_visual(ch_num, formatted_title, body)

        notices: list[str] = []
        if ch_num in milestone_clues:
            clue = milestone_clues[ch_num]
            accumulated_clues = [*accumulated_clues, clue]
            notices.append(f"收录关键卷宗：{clue.name}")

        choices: list[StoryChoiceOption] = []
        if idx + 1 < len(chapters):
            next_num, next_header, next_body = chapters[idx + 1]
            next_id = f"node_hl_ch{next_num}"
            next_title, next_couplet = _format_couplet(next_header)
            next_scene, _ = _pick_scene_visual(next_num, next_title, next_body)
            choices.append(
                StoryChoiceOption(
                    id=f"hl_canon_to_{next_num}",
                    title=f"★ 续读下回 · {next_title}",
                    tone_tag=f"全本正史 · 第 {next_num} / 120 回",
                    emotional_direction=f"顺承全本脉络，翻开{next_title}。",
                    character_focus=["贾宝玉", "林黛玉", "薛宝钗"],
                    hook_excerpt=_summarize_chapter(next_body, next_couplet),
                    consequences=[f"进入第 {next_num} 回完整正文（免 Key 即读）"],
                    preview_image_url=next_scene,
                    clears_flags=[crossroad_flag_map[ch_num]] if ch_num in crossroad_flag_map else [],
                    child_node_ids=[next_id],
                )
            )

        if ch_num in alt_branches:
            alt_choice, alt_node = alt_branches[ch_num]
            choices.append(alt_choice)
            alt_node.source_run_id = source_run_id
            nodes[alt_node.node_id] = alt_node

        if idx + 1 < len(chapters):
            choices.append(
                StoryChoiceOption(
                    id=f"hl_fork_ch{ch_num}",
                    title=f"✦ 另辟世界线 · 从第 {ch_num} 回改写下回走向",
                    tone_tag="创作者 / 读者自由分岔",
                    emotional_direction="保留前文声口与伏笔，由此回节点另起平行分支续写。",
                    character_focus=["贾宝玉", "林黛玉", "薛宝钗"],
                    hook_excerpt=f"若在第 {ch_num} 回的关键瞬间做出截然不同的抉择，大观园众人的命运将如何转折？",
                    consequences=["生成全新平行回章（需模型凭据或工作台续写）"],
                    preview_image_url=scene_url,
                )
            )
        else:
            choices.append(
                StoryChoiceOption(
                    id="hl_epilogue_after_120",
                    title="✦ 续写番外 · 青埂峰下再话情史",
                    tone_tag="全本终章番外",
                    emotional_direction="在第一百二十回顽石返青埂之后，续写空空道人抄录《石头记》后的余韵。",
                    character_focus=["贾宝玉", "林黛玉"],
                    hook_excerpt="青埂峰下雪霁天晴，那块经历过十二钗悲欢的顽石，竟在石壁上多出了一行新偈……",
                    consequences=["开启第一百二十一回番外创作"],
                    preview_image_url="/static/theater/scene-honglou-taixu.jpg",
                )
            )

        ending: StoryEndingInfo | None = None
        ending_variants: list[StoryEndingVariant] = []
        branch_label = f"后四十回全本 · 第 {ch_num} 回"
        if idx == len(chapters) - 1:
            notices.append("读罢全本，卷末另有一页，记着你沿途选下的因果。")
            ending = StoryEndingInfo(
                ending_code="hl_ending_true_120",
                title="返青埂顽石完劫 · 白茫茫大地真干净",
                tier="true",
                unlock_summary="顺应原著正史脉络（未改写中途因果）",
                epilogue=(
                    "从第八十一回芙蓉花前改诔，历经迎春血书、元妃归梦、抄家封库、还帕泪尽与白屋成婚，"
                    "终至第一百二十回顽石完劫返归青埂。全本四十回落尽繁华，留得一片白茫茫大地真干净。"
                ),
            )
            ending_variants = [
                StoryEndingVariant(
                    ending_code="hl_ending_grand_harmony",
                    title="隐藏完满真结局 · 青埂未冷，群芳同春",
                    tier="true",
                    min_flags=3,
                    unlock_summary="在后四十回中累计改写至少 3 处关键命运因果",
                    epilogue=(
                        "青埂峰下，道人抖开另册，里头落下一枚白棋子，滚到一只小泥炉底下去了。"
                        "迎春伸手去拾，探春在旁笑道：“二姐姐一向好性儿，今日输了，竟也要藏子！”"
                        "黛玉道：“是我教她藏的。你一年回来一趟，这一局完了，明儿又说走。”"
                        "宝钗不言语，只把船家来催的那张帖子，折成了一双火箸套儿。"
                        "次早宝玉扫雪，见门外多了好些脚印，进来的深，出去的浅。原来船上的行李，又一件件搬了回来。"
                    ),
                ),
                StoryEndingVariant(
                    ending_code="hl_ending_alt_south",
                    title="木石圆满结局 · 潇湘泛舟，南归烟雨",
                    tier="good",
                    any_flags=["hl_flag_mushi_vow", "hl_flag_kept_handkerchief"],
                    unlock_summary="触发第 89 回【木石明盟】或第 102 回【绛珠留春】因果",
                    epilogue=(
                        "因你在第八十九回潇湘夜誓或第一百零二回拦下旧帕，护住了木石前盟最后一线生机。"
                        "第一百二十回雪霁天明之际，宝玉不再随一僧一道杳然入荒，而是借探春早备的南下商船携痊愈的黛玉离京，"
                        "扁舟一叶没入姑苏烟雨，从此临水湘竹下，灯前读书吟诗的终究还是那两个人。"
                    ),
                ),
                StoryEndingVariant(
                    ending_code="hl_ending_alt_reform",
                    title="救世改命结局 · 探春擎天，残园存火",
                    tier="good",
                    required_flags=["hl_flag_saved_yingchun"],
                    unlock_summary="触发第 84 回【迎春脱劫 · 荣府断尾】因果",
                    epilogue=(
                        "因你在第八十四回携假契密访北静王、助探春壮士断腕清账救迎春，荣国府虽削去半爵、褪尽烈火烹油的排场，"
                        "却终究免于抄没星散。第一百二十回大雪纷飞时，紫菱洲与大观园书卷犹在，顽石回望满园微火，知尘缘未尽。"
                    ),
                ),
                StoryEndingVariant(
                    ending_code="hl_ending_alt_hearth",
                    title="红尘守灯结局 · 白屋齐眉，寒灯守岁",
                    tier="normal",
                    required_flags=["hl_flag_return_hearth"],
                    unlock_summary="触发第 105 回【寒渡归灯 · 白屋守岁】因果",
                    epilogue=(
                        "第一百二十回毘陵驿大雪漫天，宝玉望见江岸一僧一道的身影，却忽然想起白屋灯下那双生满冻疮的手。"
                        "顽石终究转身踏雪归途，把通灵玉收入旧匣，与宝钗教书支户、相濡以沫，在清寒尘世里守住了一盏不灭暖灯。"
                    ),
                ),
            ]

        mapped = _CHAPTER_VISUAL_MAP.get(ch_num)
        focus_chars = mapped[2] if mapped else ["贾宝玉", "林黛玉" if "xiaoxiang" in scene_url else "薛宝钗"]
        beats = [
            StoryVisualBeat(
                beat_id=f"hl_ch{ch_num}_b1",
                label=f"上段 · {couplet.split(' · ')[0]}",
                start_paragraph=0,
                camera_note=couplet,
                focus_characters=list(focus_chars),
                media=_media(scene_url),
            )
        ]
        if mapped and mapped[3]:
            mid_scene_url, mid_label = mapped[3]
            para_count = len([p for p in re.split(r"\r?\n\s*\r?\n|\r?\n", body) if p.strip()])
            mid_start = max(4, para_count // 2)
            beats.append(
                StoryVisualBeat(
                    beat_id=f"hl_ch{ch_num}_b2",
                    label=mid_label,
                    start_paragraph=mid_start,
                    camera_note=mid_label,
                    focus_characters=list(reversed(focus_chars)),
                    media=_media(mid_scene_url),
                )
            )

        nodes[node_id] = StoryBranchNode(
            node_id=node_id,
            parent_id=parent_id,
            choice_id=f"hl_canon_to_{ch_num}" if idx > 0 else None,
            choice_title=f"★ 续读下回 · {formatted_title}" if idx > 0 else "",
            chapter_number=ch_num,
            title=formatted_title,
            chapter_subtitle=couplet,
            branch_label=branch_label,
            status="root" if idx == 0 else "completed",
            text=body,
            summary=_summarize_chapter(body, couplet),
            media=_media(scene_url),
            ambience_preset=ambience,  # type: ignore[arg-type]
            consequence_notices=notices,
            butterfly_echoes=list(chapter_echoes.get(ch_num, [])),
            relationships=_relationships_for_chapter(ch_num),
            clues=list(accumulated_clues),
            beats=beats,
            choices=choices,
            ending=ending,
            ending_variants=ending_variants,
            source_run_id=source_run_id,
        )

    tree = StoryTree(
        tree_id=tree_id,
        work_title=work_title,
        source_filename=source_filename or "hongloumeng_81_120_full.md",
        root_node_id="root",
        active_node_id="root",
        visual_bible=visual_bible,
        fate_flags=fate_flags,
        nodes=nodes,
    )
    expand_honglou_tree(tree)
    return tree
