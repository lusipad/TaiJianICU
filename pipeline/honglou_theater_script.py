from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

from core.models.story_tree import (
    CharacterVisualAnchor,
    StoryBranchNode,
    StoryChoiceOption,
    StoryClueItem,
    StoryEndingInfo,
    StoryNodeMedia,
    StoryRelationshipState,
    StoryTree,
    StoryVisualBeat,
    VisualBible,
)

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
    85: ("/static/theater/scene-honglou-midautumn.jpg", "river_fog", ["贾宝玉", "林黛玉"], ("/static/theater/scene-honglou-ziling.jpg", "下段 · 封绣户画苑收春")),
    86: ("/static/theater/scene-honglou-ziling.jpg", "river_fog", ["薛宝钗", "贾宝玉"], ("/static/theater/scene-honglou-yaolu.jpg", "下段 · 护病姝冷阁调养")),
    87: ("/static/theater/scene-honglou-xiaoxiang.jpg", "rain_night", ["林黛玉", "薛宝钗"], None),
    88: ("/static/theater/scene-honglou-sunhouse.jpg", "teahouse_ember", ["薛宝钗", "贾迎春"], ("/static/theater/scene-honglou-ziling.jpg", "下段 · 返莲邦诗魂辞尘")),
    89: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["贾宝玉", "林黛玉"], ("/static/theater/scene-honglou-yaolu.jpg", "下段 · 闻暗许病客惊心")),
    90: ("/static/theater/scene-honglou-taixu.jpg", "river_fog", ["贾宝玉", "林黛玉"], None),
    91: ("/static/theater/scene-honglou-palace.jpg", "dawn_tension", ["贾探春", "王熙凤"], None),
    92: ("/static/theater/scene-honglou-ledger.jpg", "teahouse_ember", ["王熙凤", "贾探春"], None),
    93: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["王熙凤", "贾宝玉"], None),
    94: ("/static/theater/scene-honglou-nunnery.jpg", "river_fog", ["贾探春", "贾宝玉"], None),
    95: ("/static/theater/scene-honglou-mourning.jpg", "dawn_tension", ["贾宝玉", "王熙凤"], None),
    96: ("/static/theater/scene-honglou-ledger.jpg", "teahouse_ember", ["王熙凤", "贾探春"], None),
    97: ("/static/theater/scene-honglou-raid.jpg", "rain_night", ["王熙凤", "贾宝玉"], None),
    98: ("/static/theater/scene-honglou-sunhouse.jpg", "rain_night", ["王熙凤", "薛宝钗"], None),
    99: ("/static/theater/scene-honglou-ruins.jpg", "river_fog", ["王熙凤", "贾探春"], None),
    100: ("/static/theater/scene-honglou-harbor.jpg", "river_fog", ["贾探春", "贾宝玉"], None),
    101: ("/static/theater/scene-honglou-yaolu.jpg", "rain_night", ["林黛玉", "贾宝玉"], None),
    102: ("/static/theater/scene-honglou-xiaoxiang.jpg", "rain_night", ["林黛玉", "贾宝玉"], None),
    103: ("/static/theater/scene-honglou-furong.jpg", "rain_night", ["贾宝玉", "林黛玉"], None),
    104: ("/static/theater/scene-honglou-wedding.jpg", "teahouse_ember", ["薛宝钗", "贾宝玉"], None),
    105: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["薛宝钗", "贾宝玉"], None),
    106: ("/static/theater/scene-honglou-mourning.jpg", "river_fog", ["王熙凤", "薛宝钗"], None),
    107: ("/static/theater/scene-honglou-nunnery.jpg", "rain_night", ["贾宝玉", "薛宝钗"], None),
    108: ("/static/theater/scene-honglou-midautumn.jpg", "river_fog", ["贾宝玉", "薛宝钗"], None),
    109: ("/static/theater/scene-honglou-nunnery.jpg", "river_fog", ["贾宝玉", "贾探春"], None),
    110: ("/static/theater/scene-honglou-ziling.jpg", "teahouse_ember", ["贾宝玉", "薛宝钗"], None),
    111: ("/static/theater/scene-honglou-harbor.jpg", "river_fog", ["贾探春", "贾宝玉"], None),
    112: ("/static/theater/scene-honglou-wedding.jpg", "teahouse_ember", ["薛宝钗", "贾宝玉"], None),
    113: ("/static/theater/scene-honglou-palace.jpg", "dawn_tension", ["薛宝钗", "贾宝玉"], None),
    114: ("/static/theater/scene-honglou-taixu.jpg", "river_fog", ["贾宝玉", "林黛玉"], None),
    115: ("/static/theater/scene-honglou-raid.jpg", "dawn_tension", ["贾宝玉", "薛宝钗"], None),
    116: ("/static/theater/scene-honglou-ruins.jpg", "river_fog", ["贾宝玉", "林黛玉"], ("/static/theater/scene-honglou-furong.jpg", "下段 · 临沁芳顽石辞花")),
    117: ("/static/theater/scene-honglou-taixu.jpg", "river_fog", ["贾宝玉", "林黛玉"], None),
    118: ("/static/theater/scene-honglou-yihong.jpg", "teahouse_ember", ["贾宝玉", "薛宝钗"], None),
    119: ("/static/theater/scene-honglou-mourning.jpg", "dawn_tension", ["贾宝玉", "薛宝钗"], None),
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


def build_honglou_complete_tree(
    *,
    tree_id: str,
    source_filename: str = "",
    source_text: str = "",
    source_run_id: str = "",
) -> StoryTree:
    """Build the full 40-chapter (Ch. 81–120, ~286k chars) + 4 alternate-ending interactive StoryTree."""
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

    # 4 playable alternate-history branch endings attached to iconic chapters
    alt_branches: dict[int, tuple[StoryChoiceOption, StoryBranchNode]] = {
        84: (
            StoryChoiceOption(
                id="hl_alt_choice_save_yingchun",
                title="✦ 改写宿命 · 携旧账密访北静王，救迎春和离归园",
                tone_tag="隐结局支线 · 断腕救妹",
                emotional_direction="不坐视二姐姐沉沦狼穴，连夜偕探春、宝钗核对癸丑年虚契，请北静王斡旋清账断尾。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="若在第八十四回便趁势斩断外债毒瘤、压孙绍祖画押和离，大观园是否还能留下一脉生机？",
                consequences=["偏离原著悲剧正史", "解锁佳结局《探春擎天，残园存火》"],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_alt_save_yingchun"],
            ),
            StoryBranchNode(
                node_id="node_hl_alt_save_yingchun",
                parent_id="node_hl_ch84",
                choice_id="hl_alt_choice_save_yingchun",
                choice_title="✦ 改写宿命 · 携旧账密访北静王，救迎春和离归园",
                chapter_number=85,
                title="改写终章 · 探春擎天，残园存火",
                chapter_subtitle="支线佳结局 · 北静王斡旋断假契 · 迎春和离归紫菱",
                branch_label="✦ 改写佳结局 · 残园存火",
                status="completed",
                text=(
                    "改写回 探春擎天清旧债 迎春和离归紫菱\n\n"
                    "读罢迎春血书那夜，宝玉没有再躲回怡红院落泪，而是连夜携着那封染泪残笺敲开了秋爽斋的门。探春与宝钗灯下细检库房癸丑年旧档，果然查出孙绍祖当年那张五千两借据原系大同军马草料虚账，且外头放债暗线已有御史台风声。\n\n"
                    "次日五更，宝玉怀揣真契抄本与平儿暗送的亏空明细，孤身叩开北静王府角门。水溶展卷长叹：「荣宁诸君之中，竟是三姑娘与宝玉先见此劫！」\n\n"
                    "不出十日，贾政在北静王与探春力谏下主动上折自陈失察之罪，变卖半数浮华庄田补足官项；北静王府长史更亲持涂改假契直抵孙府，逼得孙绍祖汗流浃背画押和离。那日午后，一顶素色青轿稳稳停在紫菱洲石桥前，迎春扶着绣橘走下轿来，众姊妹围在缀锦楼前哭作一团。\n\n"
                    "这一番壮士断腕虽叫荣国府削去半爵、褪尽往日烈火烹油的排场，却在岁末风雪来袭前保住了宁荣街朱门未贴封条。粗茶淡饭的大观园里，青竹依旧在雪中挺立，替众芳留住了一炉不灭的微火。"
                ),
                summary="在第八十四回力挽狂澜：携真契请北静王斡旋清账断尾，救回迎春和离归园，荣府免遭抄没。",
                media=_media("/static/theater/scene-honglou-ziling.jpg"),
                ambience_preset="dawn_tension",
                consequence_notices=["✦ 已解锁改写佳结局：探春擎天，残园存火"],
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=1, mood="园中安稳，病势渐缓"),
                    StoryRelationshipState(character_name="薛宝钗", trust=5, tension=1, mood="同心治家，敬佩明断"),
                    StoryRelationshipState(character_name="贾探春", trust=5, tension=0, mood="力挽狂澜，不负巾帼"),
                    StoryRelationshipState(character_name="王熙凤", trust=3, tension=2, mood="卸下重担，静养知省"),
                ],
                clues=[milestone_clues[81], milestone_clues[84]],
                ending=StoryEndingInfo(
                    ending_code="hl_ending_alt_reform",
                    title="探春擎天，残园存火",
                    tier="good",
                    epilogue="你在第八十四回迎春血书之际果断破局，助探春斩断外债毒瘤、救回二姐姐。点击「世界线星图」可随时回到第八十四回，继续品读后四十回原著全本。",
                ),
            ),
        ),
        89: (
            StoryChoiceOption(
                id="hl_alt_choice_south_escape",
                title="✦ 改写宿命 · 携旧帕破金盟，趁雪夜护黛玉泛舟南归",
                tone_tag="隐结局支线 · 木石圆满",
                emotional_direction="闻听慈闱暗许婚盟，不待黛玉泪尽病重，携旧题诗绢帕借探春商船护她离开京城。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="若在第八十九回风声初漏时便毅然弃去浮名，陪林妹妹泛舟南下姑苏烟雨……",
                consequences=["改写木石前盟悲剧", "解锁佳结局《潇湘泛舟，南归烟雨》"],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                child_node_ids=["node_hl_alt_south_escape"],
            ),
            StoryBranchNode(
                node_id="node_hl_alt_south_escape",
                parent_id="node_hl_ch89",
                choice_id="hl_alt_choice_south_escape",
                choice_title="✦ 改写宿命 · 携旧帕破金盟，趁雪夜护黛玉泛舟南归",
                chapter_number=90,
                title="改写终章 · 潇湘泛舟，南归烟雨",
                chapter_subtitle="支线佳结局 · 识破婚盟弃虚名 · 姑苏竹院伴诗书",
                branch_label="✦ 改写佳结局 · 潇湘南归",
                status="completed",
                text=(
                    "改写回 破金盟雪夜离朱门 泛扁舟烟雨归姑苏\n\n"
                    "听见暖阁暗议婚盟那夜，宝玉没有再等命运发落。他径赴潇湘馆，折下窗瓶青竹一分为二，又捧出那方二尺旧题诗绢帕，郑重对黛玉与紫鹃道：「这府里真到了急眼时，谁也护不住咱们。姑苏林家旧宅尚有薄田，三妹妹已替咱们暗备了南下商船——妹妹若信我，今夜便随我走！」\n\n"
                    "三更细雪中，后角门悄然开启。探春亲自送至通州运河码头，将细软与江南旧宅契纸塞入紫鹃手中，含泪笑道：「二哥哥这一去虽再不是富贵公子，可比困在将倾的大牢里强百倍。林姐姐回江南水土调养，定能康健。」\n\n"
                    "乌篷船竹篙一点，缓缓没入茫茫水雾。翌年暮春，姑苏临水小院里新翠湘竹摇曳在细雨中，案头摊着补完的诗稿与泛黄旧帕。黛玉病容渐褪，含笑听宝玉轻念新词——原来世间最难得的，是在风雪未落前，敢为所爱弃去虚名的那一念清醒。"
                ),
                summary="在第八十九回闻讯果断携黛玉乘船南归姑苏，逃离金玉暗局与抄家风波，终成木石前盟。",
                media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
                ambience_preset="rain_night",
                consequence_notices=["✦ 已解锁改写佳结局：潇湘泛舟，南归烟雨"],
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=0, mood="江南烟雨，病愈心安"),
                    StoryRelationshipState(character_name="薛宝钗", trust=3, tension=1, mood="闻讯默叹，各自安好"),
                    StoryRelationshipState(character_name="贾探春", trust=5, tension=1, mood="尺素常通，欣慰知己"),
                    StoryRelationshipState(character_name="王熙凤", trust=1, tension=3, mood="机关落空，徒留长叹"),
                ],
                clues=[milestone_clues[81], milestone_clues[84], milestone_clues[89]],
                ending=StoryEndingInfo(
                    ending_code="hl_ending_alt_south",
                    title="潇湘泛舟，南归烟雨",
                    tier="good",
                    epilogue="你在第八十九回改写了木石前盟的悲剧，让黛玉得以重归江南烟雨。随时可在「世界线星图」回到第八十九回，继续阅读完整后四十回正史。",
                ),
            ),
        ),
        102: (
            StoryChoiceOption(
                id="hl_alt_choice_keep_daiyu",
                title="✦ 改写宿命 · 破礼法冲入潇湘馆，拦下旧帕共守残灯",
                tone_tag="隐结局支线 · 逆天护芳",
                emotional_direction="在第一百零二回黛玉还帕泪尽前夕破开层层阻拦，亲赴潇湘馆守在她榻前拒不离步。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="若那夜宝玉不再被礼法与病魇困住，硬生生撞开潇湘馆的门，接住她递来的那方旧帕……",
                consequences=["改写绛珠泪尽诀别", "解锁佳结局《潇湘不灭，竹影长守》"],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                child_node_ids=["node_hl_alt_keep_daiyu"],
            ),
            StoryBranchNode(
                node_id="node_hl_alt_keep_daiyu",
                parent_id="node_hl_ch102",
                choice_id="hl_alt_choice_keep_daiyu",
                choice_title="✦ 改写宿命 · 破礼法冲入潇湘馆，拦下旧帕共守残灯",
                chapter_number=103,
                title="改写终章 · 潇湘不灭，竹影长守",
                chapter_subtitle="支线佳结局 · 踏破礼法拦还帕 · 孤灯相依度寒冬",
                branch_label="✦ 改写佳结局 · 竹影长守",
                status="completed",
                text=(
                    "改写回 破礼法宝玉守潇湘 留残灯绛珠续微命\n\n"
                    "听说紫鹃送还那方旧题诗绢帕，宝玉竟如大梦初醒，甩开拦在廊下的婆子丫鬟，顶着彻骨寒风直闯潇湘馆。推开雕花木门时，黛玉正靠在孤灯下喘息，面前的青竹诗匣才刚刚合上。\n\n"
                    "「妹妹，这帕子我不要你还！」宝玉扑到榻前，将她冰凉的手紧紧捂在掌心，眼泪滚落在月白衾被上，「什么金玉良缘、什么富贵门第，如今荣府都已抄得干干净净，还有什么礼法能拦着我守在你身边？你若不肯活，我便带着这块顽石一起化作灰尘！」\n\n"
                    "黛玉怔怔望着他，原本已熄了一半的眼神竟缓缓重新聚起微光。紫鹃连忙端来温热的参汤，哭着劝道：「姑娘快喝一口罢，二爷这回是真的明白过来了！」\n\n"
                    "那夜潇湘馆的灯火彻夜未灭。次日宝玉当着贾政与王夫人磕头明志，宝钗亦宽怀成全，退还金锁婚议。虽从此布衣粗食、迁居城南小院，可每逢秋雨打竹，灯下读书吟诗的，终究还是那两个人。"
                ),
                summary="在第一百零二回还帕诀别之际冲破阻拦守住黛玉，获宝钗宽怀成全，两人布衣相守城南小院。",
                media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
                ambience_preset="rain_night",
                consequence_notices=["✦ 已解锁改写佳结局：潇湘不灭，竹影长守"],
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=0, mood="破镜重圆，残灯续命"),
                    StoryRelationshipState(character_name="薛宝钗", trust=4, tension=1, mood="大度成全，各得其所"),
                    StoryRelationshipState(character_name="贾探春", trust=5, tension=1, mood="远海闻喜，遥寄锦书"),
                    StoryRelationshipState(character_name="王熙凤", trust=1, tension=2, mood="世事看淡，无复争竞"),
                ],
                clues=[milestone_clues[81], milestone_clues[89], milestone_clues[102]],
                ending=StoryEndingInfo(
                    ending_code="hl_ending_alt_keep_daiyu",
                    title="潇湘不灭，竹影长守",
                    tier="good",
                    epilogue="你在第一百零二回最痛的还帕瞬间改写了结局，留住了潇湘馆不灭的灯火。点击「世界线星图」可随时回到正史，直读至第一百二十回大结局。",
                ),
            ),
        ),
        105: (
            StoryChoiceOption(
                id="hl_alt_choice_stay_baochai",
                title="✦ 改写宿命 · 熄焚烛念及宝钗全义，留守白屋相濡以沫",
                tone_tag="常结局支线 · 齐眉守家",
                emotional_direction="不焚喜烛绝尘而去，感念宝钗白屋承冷、扶危支户之义，留守人间与她共撑残局。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="若顽石终究放不下眼前这位素衣守灯的贤妻，收起出尘之念与她共度寒冬……",
                consequences=["改写宝玉出家离别", "解锁常结局《白屋齐眉，寒灯守岁》"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_alt_stay_baochai"],
            ),
            StoryBranchNode(
                node_id="node_hl_alt_stay_baochai",
                parent_id="node_hl_ch105",
                choice_id="hl_alt_choice_stay_baochai",
                choice_title="✦ 改写宿命 · 熄焚烛念及宝钗全义，留守白屋相濡以沫",
                chapter_number=106,
                title="改写终章 · 白屋齐眉，寒灯守岁",
                chapter_subtitle="支线常结局 · 念贤妻寒夜支户 · 顽石留尘伴烟火",
                branch_label="❖ 改写常结局 · 白屋齐眉",
                status="completed",
                text=(
                    "改写回 熄残烛顽石惜贤妻 守白屋宝钗共寒灯\n\n"
                    "喜烛将燃尽时，宝玉望着案前正在灯下替自己补缀旧袄的宝钗——往日衡芜苑里那个从容雍容的大家闺秀，如今为了撑持这座抄后空屋，十指已生了细细的冻疮，却从未在他面前吐过半个怨字。\n\n"
                    "宝玉忽然放下手中意欲弃去的玉匣，轻轻替她披上一件半旧棉氅，低声道：「林妹妹的恩情，我一辈子刻在骨头里，逢年过节自有香火诗笺相祭；可你既陪我熬过这白屋寒冬，我若拍拍袖子躲进大荒，倒真成了薄情负义的顽石。」\n\n"
                    "宝钗手里的针线微微一停，泪珠终于无声滴在素缎上，半晌才轻声笑道：「难得你肯说一句人间的实在话。茶快凉了，趁热喝罢。」\n\n"
                    "此后宝玉收起痴顽，随贾政与贾兰整理旧书、教馆糊口。虽终究意难平、每逢深秋雨夜仍会独对湘竹出神，可这人间寒夜里，总还有一盏为他留着的暖灯。"
                ),
                summary="感念宝钗白屋承冷之义，宝玉放弃出尘归隐，留守人间与宝钗相濡以沫、教书支户。",
                media=_media("/static/theater/scene-honglou-yihong.jpg"),
                ambience_preset="teahouse_ember",
                consequence_notices=["❖ 已解锁改写常结局：白屋齐眉，寒灯守岁"],
                relationships=[
                    StoryRelationshipState(character_name="林黛玉", trust=5, tension=1, mood="香魂长祭，永铭心底"),
                    StoryRelationshipState(character_name="薛宝钗", trust=5, tension=0, mood="相濡以沫，寒灯相守"),
                    StoryRelationshipState(character_name="贾探春", trust=4, tension=1, mood="闻兄持家，倍感欣慰"),
                    StoryRelationshipState(character_name="王熙凤", trust=2, tension=1, mood="往事如烟，各安天命"),
                ],
                clues=[milestone_clues[81], milestone_clues[102]],
                ending=StoryEndingInfo(
                    ending_code="hl_ending_alt_baochai",
                    title="白屋齐眉，寒灯守岁",
                    tier="normal",
                    epilogue="你选择了人间的烟火与担当，留下来陪伴白屋守灯的宝钗。随时可在「世界线星图」回到第一百零五回，继续直读至第一百二十回雪夜返青埂真结局。",
                ),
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
        branch_label = f"后四十回全本 · 第 {ch_num} 回"
        if idx == len(chapters) - 1:
            branch_label = "★ 真结局 · 返青埂顽石完劫"
            notices.append("★ 已读毕全本第 120 回真结局：返青埂顽石完劫，抄情史空空收缘")
            ending = StoryEndingInfo(
                ending_code="hl_ending_true_120",
                title="返青埂顽石完劫 · 白茫茫大地真干净",
                tier="true",
                epilogue=(
                    "从第八十一回芙蓉花前改诔，历经迎春血书、元妃归梦、抄家封库、还帕泪尽与白屋成婚，"
                    "终至第一百二十回顽石完劫返归青埂。全本四十回、二十八万余字至此圆满落幕。"
                ),
            )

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
            relationships=_relationships_for_chapter(ch_num),
            clues=list(accumulated_clues),
            beats=beats,
            choices=choices,
            ending=ending,
            source_run_id=source_run_id,
        )

    return StoryTree(
        tree_id=tree_id,
        work_title=work_title,
        source_filename=source_filename or "hongloumeng_81_120_full.md",
        root_node_id="root",
        active_node_id="root",
        visual_bible=visual_bible,
        nodes=nodes,
    )
