from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from core.llm.litellm_client import LiteLLMService
from core.models.revival import (
    DirectorArcOption,
    DirectorArcOptions,
    RevivalTrustReport,
    SelectedArc,
    WorkSkill,
)
from core.models.story_tree import (
    CharacterVisualAnchor,
    StoryBranchNode,
    StoryChoiceOption,
    StoryNodeMedia,
    StoryTree,
    StoryVisualBeat,
    VisualBible,
)
from pipeline.revival import ChapterSplitter, _chinese_char_count

_TONE_TAGS = ("稳健追查", "暗流试探", "破局险招")


class _GeneratedChoicePayload(BaseModel):
    id: str = ""
    title: str
    tone_tag: str = "剧情分岔"
    hook_excerpt: str = ""
    character_focus: list[str] = Field(default_factory=list)
    emotional_direction: str = ""
    must_happen: list[str] = Field(default_factory=list)
    must_not_break: list[str] = Field(default_factory=list)
    consequences: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    scene_visual_hint: str = ""


class _GeneratedChoiceBundle(BaseModel):
    choices: list[_GeneratedChoicePayload] = Field(min_length=3, max_length=3)


class StoryTreeStore:
    FILENAME = "story_tree.json"

    def path_for(self, session_dir: Path) -> Path:
        return session_dir / self.FILENAME

    def load(self, session_dir: Path) -> StoryTree | None:
        path = self.path_for(session_dir)
        if not path.is_file():
            return None
        return StoryTree.model_validate_json(path.read_text(encoding="utf-8"))

    def save(self, session_dir: Path, tree: StoryTree) -> Path:
        session_dir.mkdir(parents=True, exist_ok=True)
        path = self.path_for(session_dir)
        updated = tree.model_copy(update={"updated_at": datetime.now(timezone.utc)})
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(updated.model_dump_json(indent=2), encoding="utf-8")
        tmp.replace(path)
        return path


def _summarize_text(text: str, limit: int = 120) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def _detect_last_chapter_number(source_text: str) -> int:
    chapters = ChapterSplitter().split(source_text or "")
    numbered = [item.chapter_number for item in chapters if item.chapter_number is not None]
    if numbered:
        return max(numbered)
    return len(chapters) if chapters else 0


def _default_visual_bible(
    *,
    work_title: str,
    source_text: str,
    work_skill: WorkSkill | None = None,
) -> VisualBible:
    sample = (source_text or "")[:1500]
    anchors: list[CharacterVisualAnchor] = []
    if work_skill and work_skill.character_voice_map:
        palettes = ("墨青与冷银", "月白与青灰", "玄黑与铜金", "绛红与暗金")
        for idx, card in enumerate(work_skill.character_voice_map[:5]):
            anchors.append(
                CharacterVisualAnchor(
                    name=card.character_name,
                    appearance=card.voice_summary or f"贴合《{work_title}》原著神态与气质的人物形象",
                    costume="贴合原著时代与身份的服饰，材质真实克制",
                    color_accent=palettes[idx % len(palettes)],
                    portrait_prompt=(
                        f"{card.character_name}，半身电影剧照立绘，神态克制有戏，"
                        f"主色调{palettes[idx % len(palettes)]}，背景虚化"
                    ),
                )
            )

    if any(token in sample for token in ("雨", "义庄", "城守司", "黑玉", "捕头", "青石城")):
        return VisualBible(
            art_style="东方悬疑武侠电影概念插画，湿润青石古巷、雨夜冷月与旧灯暖火对比，写实克制笔触，无文字水印",
            palette="青灰夜雨、墨青、残灯暖橙、暗铜金",
            lighting="潮湿石板反光、灯笼局部暖光、冷月轮廓逆光",
            camera_language="16:9 宽银幕电影构图，前景雨丝与门框遮挡制造窥视纵深",
            negative_prompt="文字, 字幕, 水印, 现代建筑, 霓虹赛博, 过度美颜, 畸变手部",
            character_anchors=anchors,
        )
    if any(token in sample for token in ("大观园", "贾", "宝玉", "黛玉", "丫鬟", "回")):
        return VisualBible(
            art_style="古典工笔与电影布景融合的清代府邸写实插画，庭院花影、纱窗烛火、温润雅致，无文字水印",
            palette="宣纸暖白、黛青、松烟墨、茜红点缀",
            lighting="窗棂散射日光或内室灯烛柔光，层次细腻",
            camera_language="16:9 电影长卷构图，门廊隔断与人物神情呼应",
            negative_prompt="文字, 水印, 现代服饰, 廉价网游光效, 畸变五官",
            character_anchors=anchors,
        )
    return VisualBible(
        art_style=f"贴合《{work_title}》气质的电影感叙事插画，光影克制、人物情绪含蓄真实，无文字水印",
        palette="深墨灰、暖铜金、冷雾蓝灰",
        lighting="自然侧逆光与戏剧化局部光源，强调空气质感",
        camera_language="16:9 电影宽画幅，中景与特写交替，留出下方对话字幕空间",
        negative_prompt="文字, 水印, 塑料质感, 过曝霓虹, 畸变人物",
        character_anchors=anchors,
    )


def _choice_from_director_option(
    option: DirectorArcOption,
    index: int,
    *,
    work_title: str,
) -> StoryChoiceOption:
    tone = _TONE_TAGS[index % len(_TONE_TAGS)]
    focus = "、".join(option.character_focus) if option.character_focus else "主角"
    first_event = option.must_happen[0] if option.must_happen else option.title
    hook = option.emotional_direction.strip()
    if hook and not hook.endswith(("。", "！", "？")):
        hook += "。"
    if first_event and first_event not in hook:
        hook = f"{hook}下一幕聚焦：{first_event}" if hook else first_event
    visual_hint = f"《{work_title}》{option.title}场景，焦点人物：{focus}，核心动作：{first_event}"
    return StoryChoiceOption(
        id=option.id,
        title=option.title,
        tone_tag=tone,
        hook_excerpt=hook,
        character_focus=list(option.character_focus),
        emotional_direction=option.emotional_direction,
        must_happen=list(option.must_happen),
        must_not_break=list(option.must_not_break),
        consequences=list(option.consequences),
        risk_flags=list(option.risk_flags),
        scene_visual_hint=visual_hint,
    )


def _fallback_choices_for_node(
    *,
    work_title: str,
    node: StoryBranchNode,
    work_skill: WorkSkill | None,
    goal_hint: str = "",
) -> list[StoryChoiceOption]:
    next_chapter = node.chapter_number + 1
    characters = (
        [item.character_name for item in work_skill.character_voice_map[:3]]
        if work_skill and work_skill.character_voice_map
        else []
    )
    lead = characters[0] if characters else "主角"
    foil = characters[1] if len(characters) > 1 else "关键人物"
    open_thread = (
        work_skill.open_threads[0]
        if work_skill and work_skill.open_threads
        else (goal_hint.strip() or "顺着上一章留下的线索继续推进")
    )
    second_thread = (
        work_skill.open_threads[1]
        if work_skill and len(work_skill.open_threads) > 1
        else f"试探{foil}尚未说出口的真正立场"
    )
    hard_rules = (work_skill.forbidden_moves[:2] if work_skill else []) or (
        work_skill.world_rules[:2] if work_skill else []
    )
    tail_anchor = _summarize_text(node.text[-220:] if node.text else node.summary, limit=70)
    prefix = f"ch{next_chapter}_{uuid.uuid4().hex[:6]}"
    return [
        StoryChoiceOption(
            id=f"{prefix}_investigate",
            title="顺藤摸瓜 · 暗查旧物与痕迹",
            tone_tag="稳健追查",
            hook_excerpt=f"接住上文余波（{tail_anchor}），{lead}按捺锋芒，从眼前遗留的细节反推背后之人。",
            character_focus=[lead],
            emotional_direction=f"克制冷静，把疑点压在细节和观察里，让{lead}先摸清局势再落子。",
            must_happen=[goal_hint.strip() or open_thread],
            must_not_break=hard_rules,
            consequences=["文风衔接最稳", "线索逐步收拢", "保留悬念空间"],
            risk_flags=["正面爆发延后"],
            scene_visual_hint=f"《{work_title}》第{next_chapter}章，{lead}在暗影灯火下审视线索物件，静谧悬疑",
        ),
        StoryChoiceOption(
            id=f"{prefix}_probe",
            title="当面试探 · 话锋藏机",
            tone_tag="暗流试探",
            hook_excerpt=f"{lead}与{foil}在狭路短兵相接，几句看似寻常的试探，逼出对方一句露馅的话。",
            character_focus=[lead, foil] if foil != lead else [lead],
            emotional_direction=f"机锋暗藏，通过称呼、停顿与反问显出{lead}与{foil}之间摇摇欲坠的信任。",
            must_happen=[second_thread],
            must_not_break=hard_rules,
            consequences=["对白张力极强", "人物关系发生实质偏移", "更容易凸显角色声口"],
            risk_flags=["需防止情绪外泄过满"],
            scene_visual_hint=f"《{work_title}》第{next_chapter}章，{lead}与{foil}对峙，半明半暗侧逆光，剑拔弩张",
        ),
        StoryChoiceOption(
            id=f"{prefix}_gamble",
            title="险中破局 · 主动掀桌逼对手现身",
            tone_tag="破局险招",
            hook_excerpt=f"不再被动接招，{lead}反手设局，把暗处的第三股势力直接逼进亮处。",
            character_focus=characters[:2] or [lead],
            emotional_direction=f"压迫感陡升，{lead}在退路将断之际押上筹码，换取一次反转。",
            must_happen=[
                goal_hint.strip() or f"{lead}主动打破僵局并引发不可逆的代价",
            ],
            must_not_break=hard_rules,
            consequences=["戏剧冲突最烈", "世界线走向明显分岔", "后续代价沉重"],
            risk_flags=["需要严格守住原著战力与事实边界"],
            scene_visual_hint=f"《{work_title}》第{next_chapter}章高潮场面，骤雨或夜色中冲突骤起，强戏剧光影",
        ),
    ]


class StoryTreeService:
    def __init__(self, store: StoryTreeStore | None = None):
        self.store = store or StoryTreeStore()

    def build_initial_tree(
        self,
        *,
        tree_id: str,
        work_title: str,
        source_filename: str,
        source_text: str,
        work_skill: WorkSkill | None = None,
        arc_options: DirectorArcOptions | None = None,
        selected_arc: SelectedArc | None = None,
        latest_chapter_number: int | None = None,
        latest_chapter_text: str | None = None,
        latest_chapter_title: str | None = None,
        latest_chapter_status: str | None = None,
        trust_report: RevivalTrustReport | None = None,
        quality_summary: str = "",
        source_run_id: str | None = None,
    ) -> StoryTree:
        root_chapter_number = _detect_last_chapter_number(source_text)
        visual_bible = _default_visual_bible(
            work_title=work_title,
            source_text=source_text,
            work_skill=work_skill,
        )
        root_choices = (
            [
                _choice_from_director_option(option, idx, work_title=work_title)
                for idx, option in enumerate(arc_options.options)
            ]
            if arc_options and arc_options.options
            else []
        )
        root_node = StoryBranchNode(
            node_id="root",
            parent_id=None,
            chapter_number=root_chapter_number,
            title=f"原稿止步（共 {root_chapter_number} 章）" if root_chapter_number else "原稿起点",
            branch_label="原著正史",
            text=source_text.strip(),
            summary=_summarize_text(source_text[-360:] if source_text else "", limit=130),
            status="root",
            source_run_id=source_run_id,
            choices=root_choices,
        )
        if not root_node.choices:
            root_node.choices = _fallback_choices_for_node(
                work_title=work_title,
                node=root_node,
                work_skill=work_skill,
            )

        nodes: dict[str, StoryBranchNode] = {"root": root_node}
        active_node_id = "root"

        if latest_chapter_text and latest_chapter_text.strip():
            chapter_num = latest_chapter_number or (root_chapter_number + 1)
            chosen_option = None
            if selected_arc:
                chosen_option = next(
                    (item for item in root_node.choices if item.id == selected_arc.selected_option_id),
                    None,
                )
            if chosen_option is None and root_node.choices:
                chosen_option = root_node.choices[0]

            child_id = f"node_ch{chapter_num}_1"
            mapped_status: str = "completed"
            if latest_chapter_status in {"completed_with_warnings", "warning"}:
                mapped_status = "completed_with_warnings"
            elif latest_chapter_status == "failed":
                mapped_status = "failed"
            child_node = StoryBranchNode(
                node_id=child_id,
                parent_id="root",
                chapter_number=chapter_num,
                title=latest_chapter_title or (chosen_option.title if chosen_option else f"第{chapter_num}章续写"),
                branch_label=chosen_option.tone_tag if chosen_option else "首条续写线",
                choice_id=chosen_option.id if chosen_option else None,
                choice_title=chosen_option.title if chosen_option else "",
                variant_index=1,
                text=latest_chapter_text.strip(),
                summary=_summarize_text(latest_chapter_text, limit=130),
                status=mapped_status,  # type: ignore[arg-type]
                trust_status=trust_report.status if trust_report else None,
                quality_summary=quality_summary,
                source_run_id=source_run_id,
            )
            child_node.choices = _fallback_choices_for_node(
                work_title=work_title,
                node=child_node,
                work_skill=work_skill,
            )
            if chosen_option is not None:
                chosen_option.child_node_ids.append(child_id)
            nodes[child_id] = child_node
            active_node_id = child_id

        return StoryTree(
            tree_id=tree_id,
            work_title=work_title,
            source_filename=source_filename,
            root_node_id="root",
            active_node_id=active_node_id,
            visual_bible=visual_bible,
            nodes=nodes,
        )

    def build_sample_interactive_tree(
        self,
        *,
        tree_id: str,
        source_filename: str,
        source_text: str,
        showcase_excerpt: str,
        evaluation_summary: str,
        source_run_id: str,
    ) -> StoryTree:
        work_title = "雨夜追魂"
        visual_bible = VisualBible(
            art_style="东方悬疑武侠电影概念插画，青石城雨夜冷月、旧灯笼暖火与墨青劲装，写实电影颗粒感，无文字水印",
            palette="青灰湿石板、深墨青、冷月银白、灯火暗铜金",
            lighting="雨雾冷月轮廓光 + 室内摇曳豆灯暖光，高对比电影明暗",
            camera_language="16:9 宽银幕影游镜头，前景门框与雨帘营造纵深",
            negative_prompt="文字, 字幕, 水印, 现代服饰, 廉价光效, 多余手指",
            character_anchors=[
                CharacterVisualAnchor(
                    name="沈照",
                    appearance="清瘦沉静的年轻掌柜，眉峰微锁，眼底克制警觉，手里常拎一盏旧铜柄风灯",
                    costume="深青粗布直裰外罩半湿油布短氅，袖口藏细刃",
                    color_accent="深青与暗铜金",
                    portrait_prompt="沈照，东方古风悬疑男主，手提旧风灯立于雨夜青石门廊下，沉静警觉，电影剧照半身像",
                    portrait_url="/static/theater/portrait-shenzhao.jpg",
                ),
                CharacterVisualAnchor(
                    name="苏晚",
                    appearance="眉眼清冷、神色克制的女客卿，脸色微白却目光如刃",
                    costume="墨青窄袖劲装，腰悬短刃，肩头带微湿雨痕",
                    color_accent="墨青与冷银",
                    portrait_prompt="苏晚，东方武侠女客卿，墨青劲装佩短刃，冷月微光映面，眼神复杂沉着，电影半身剧照",
                    portrait_url="/static/theater/portrait-suwan.jpg",
                ),
                CharacterVisualAnchor(
                    name="顾行舟",
                    appearance="温雅世家公子皮相下藏着深重疲惫与城府，指节修长微紧",
                    costume="月白长衫配暗纹玉带，立于窗影边缘半明半暗",
                    color_accent="月白与阴影灰",
                    portrait_prompt="顾行舟，月白长衫世家公子立于木窗阴影处，眉眼温润却透出戒备，电影半身剧照",
                    portrait_url="/static/theater/portrait-guxingzhou.jpg",
                ),
            ],
        )

        root_choices = [
            StoryChoiceOption(
                id="branch_warehouse",
                title="旧货栈暗会 · 先保苏晚并审顾行舟",
                tone_tag="稳健追查",
                hook_excerpt="雨停之后，城西旧货栈后院门虚掩着。沈照推门而入，先按住刀柄，把铜扣、假账和黑玉的疑点摆上桌面。",
                character_focus=["沈照", "苏晚", "顾行舟"],
                emotional_direction="克制压迫，三方各怀顾忌，在旧账与真假承诺间互探底牌。",
                must_happen=["在旧货栈会合苏晚与顾行舟", "追问顾家半块黑玉的失踪真相", "定下子时南渡口的赴约之计"],
                must_not_break=["沈照尚未见到真正黑玉全貌", "不直接揭开幕后黑手全部底牌"],
                consequences=["保住三方脆弱同盟", "摸清城守司换人内情", "将决战压向子时南渡口"],
                risk_flags=["顾行舟仍可能留有后手"],
                scene_visual_hint="雨后青石城西旧货栈后院，半轮冷月与虚掩木门漏出豆大灯火，沈照推门望见桌边苏晚与窗影里的顾行舟",
                preview_image_url="/static/theater/scene-warehouse.jpg",
                child_node_ids=["node_ch3_warehouse"],
            ),
            StoryChoiceOption(
                id="branch_tail_captain",
                title="反盯黑线捕头 · 顺藤摸出第三股势力",
                tone_tag="暗流试探",
                hook_excerpt="沈照没有在铺子里与城守司硬耗，而是故意交出半本旧账册，转头借雨巷暗道尾随那名刀鞘缠黑线的捕头。",
                character_focus=["沈照", "顾行舟"],
                emotional_direction="孤身涉险的冷峻追踪，用市井暗巷与细节反衬城中暗流。",
                must_happen=["借旧账脱身并盯梢黑线捕头", "发现黑线记号通向城守司之外的秘点", "截获一条关于南渡口火光颜色的暗号"],
                must_not_break=["不能让苏晚提前脱离险境", "保持青石城压抑写实基调"],
                consequences=["提前拿到第三股势力的接头信号", "顾行舟被迫独自面对城守司压力", "南渡口局势出现新变数"],
                risk_flags=["可能误了救援苏晚的先机"],
                scene_visual_hint="雨夜湿滑青石窄巷，屋檐滴水，沈照隐在廊柱暗影里盯着前方刀鞘缠黑线的带甲捕头",
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch3_tail"],
            ),
            StoryChoiceOption(
                id="branch_confront_gate",
                title="当街亮扣 · 逼城守司与顾家摊牌",
                tone_tag="破局险招",
                hook_excerpt="铺门被踹开的刹那，沈照不退反进，指间夹起那枚带刮痕的铜扣，当着整条长街的眼线问那捕头：‘这记号，城守大人认不认？’",
                character_focus=["沈照", "顾行舟"],
                emotional_direction="锋芒毕露的险招，在最窄的缝隙里把暗案炸到明面。",
                must_happen=["在沈家铺门前正面试探黑线捕头", "借路人围观逼捕头露出破绽", "引发第三股势力提前收网"],
                must_not_break=["沈照仍需凭智谋而非夸张神功脱身"],
                consequences=["彻底打乱幕后势力节奏", "全城风声骤紧", "开启高烈度逃亡与反杀世界线"],
                risk_flags=["极易暴露黑玉秘密并牵连沈家铺子"],
                scene_visual_hint="清晨湿冷长街，被踹开的沈家木铺门前，带甲捕头按刀而立，沈照掌心托起暗铜扣与对方目光相撞",
                preview_image_url="/static/theater/scene-yizhuan.jpg",
                child_node_ids=[],
            ),
        ]

        next_choices_warehouse = [
            StoryChoiceOption(
                id="ch4_fire_signal",
                title="子时南渡口 · 先辨火光再现身",
                tone_tag="稳健追查",
                hook_excerpt="顾行舟临走前提醒过‘先看火光颜色’。子时雾起，江岸芦苇深处先后燃起青绿与赤红两簇火把。",
                character_focus=["沈照", "苏晚"],
                emotional_direction="极度警觉，在江雾与真假暗号之间做出致命判断。",
                must_happen=["抵达雾锁南渡口", "辨别两处火光的真伪陷阱"],
                must_not_break=["延续上一章关于铜扣与旧旗的伏笔"],
                consequences=["识破假口令埋伏", "接近黑旗营真正遗部"],
                risk_flags=["稍有迟疑便会失手"],
                scene_visual_hint="子时大雾弥漫的南渡口江岸，乌篷船剪影与远岸青红两色微弱火光倒映江面",
                preview_image_url="/static/theater/scene-ferry.jpg",
            ),
            StoryChoiceOption(
                id="ch4_split_ambush",
                title="兵分两路 · 让顾行舟做饵引出幕后人",
                tone_tag="暗流试探",
                hook_excerpt="沈照把铜扣递给顾行舟：‘你去渡口正岸赴约，我绕去上游废窑——看究竟是谁想借你的手杀我。’",
                character_focus=["沈照", "顾行舟", "苏晚"],
                emotional_direction="既合作又提防，把试探推进到生死一线。",
                must_happen=["说服顾行舟充当明面诱饵", "沈照与苏晚从水路侧翼包抄"],
                must_not_break=["保持顾行舟立场悬而未决"],
                consequences=["看清顾行舟究竟忠奸", "有机会生擒第三股势力头目"],
                risk_flags=["若顾行舟反水，沈照将腹背受敌"],
                scene_visual_hint="夜雾渡口木栈道与上游废弃砖窑，一明一暗两盏孤灯遥相对峙",
                preview_image_url="/static/theater/scene-tail.jpg",
            ),
            StoryChoiceOption(
                id="ch4_burn_ledger",
                title="火烧旧货栈 · 伪造灭口反客为主",
                tone_tag="破局险招",
                hook_excerpt="与其按敌人的时辰去送死，不如先让城西起一场大火——叫城守司和黑线人马自己撞在一起。",
                character_focus=["沈照", "苏晚"],
                emotional_direction="孤注一掷的凌厉决断，彻底改写青石城夜局。",
                must_happen=["在货栈设下假死脱身之局", "借混乱反搜城守司证物房"],
                must_not_break=["不能凭空出现未交代的帮手"],
                consequences=["彻底跳出敌人剧本", "可能错失原定渡口接头人"],
                risk_flags=["火势失控会引来全城戒严"],
                scene_visual_hint="青石城西夜空骤起火光，浓烟映红雨后屋瓦，两道墨青身影翻墙隐入暗巷",
                preview_image_url="/static/theater/scene-warehouse.jpg",
            ),
        ]

        tail_branch_text = """第三章 黑线捕头

铺门外的雨气混着铁甲锈味扑进堂屋。沈照没动柜台后的细刃，只将账房抽屉拉开半寸，抽出那本前年记旧货折损的蓝皮薄册，往柜面上一推。

“城守司要查封，沈某不敢拦。”他抬眼看着为首的捕头，语气平得像谈一笔寻常盐茶生意，“只是昨夜义庄的尸身若真牵扯北境旧案，这本老账带回衙门，怕得由城守大人亲自画押才好交差。”

那捕头目光在账册上顿了一息，又扫过一旁垂袖静立的顾行舟。刀鞘上那缕极细的黑线垂在虎口边，随着他拇指摩挲刀格微微晃动。

“顾公子倒清闲，一大早来沈家铺子品茶？”捕头皮笑肉不笑。

顾行舟轻掸袖口并不存在的灰：“城里商路要紧，沈东家的货若封了，顾家船行也得跟着误工。官爷拿了账册便请回吧，省得街坊看热闹，传出些不好听的风声。”

捕头哼了一声，抬手示意两名衙役抄走账册，临出门前却回头深深看了沈照一眼：“少东家脚底干净些。今晚城南风大，别乱跑。”

马蹄声才拐过街口，沈照便吹灭柜台上的残灯，抓起油布短氅绕进后院柴门。顾行舟在身后低唤了一声：“你真要一个人跟上去？”

“铺子留给你盯着。”沈照头也不回，脚步已踩进湿滑的后巷青石板，“那根黑线不是官衙的系法——是军中绑夜袭箭囊的死结。他们若不是城守司的人，这本账册绝不会进衙门证物房。”

雨丝又细细飘了下来。沈照沿着排水沟的屋檐影一路斜插过三条冷巷，果然在城隍庙后的荒茶寮外，看见那名捕头甩开了两名随行衙役，独自拐进一扇半塌的木门。

茶寮里没有点灯，只有炭盆里余着几点暗红火星。门缝里飘出一句极低的话，声音沙哑得像砂纸擦过铁片：

“顾家的人盯紧了。子时南渡口，只认青火，见红灯便动手——黑玉合不拢，就把姓沈的和姓苏的一并沉江。”

沈照指节一紧，掌心铜扣硌进肉里。

原来顾行舟没骗他。可炭盆边那只伸出来接账册的手，袖口绣的，偏偏是顾家船行管事才用的暗云纹。"""

        next_choices_tail = [
            StoryChoiceOption(
                id="ch4_tail_ambush",
                title="借青火伪装 · 混入渡口反制船行内鬼",
                tone_tag="稳健追查",
                hook_excerpt="知道了‘只认青火’和顾家船行内鬼的底细，沈照决定先按兵不动，在子时之前悄悄换掉渡口信号灯。",
                character_focus=["沈照", "苏晚"],
                emotional_direction="不动声色将计就计，把内鬼和外敌一网打尽。",
                must_happen=["查明顾家船行内鬼身份", "利用青火暗号在南渡口设伏"],
                must_not_break=["不能跳过救苏晚的关键冲突"],
                consequences=["掌握最大信息优势", "有机会揭开顾家内部分裂真相"],
                risk_flags=["一旦识破便退无可退"],
                scene_visual_hint="城隍庙荒茶寮外的细雨长巷，沈照捏紧暗铜扣望向远处江岸雾色",
            ),
            StoryChoiceOption(
                id="ch4_tail_confront_gu",
                title="回返试探顾行舟 · 拆穿船行暗云纹",
                tone_tag="暗流试探",
                hook_excerpt="沈照提着一身冷雨折回沈家铺子，把看见的暗云纹抛给顾行舟——这一次，连温雅的面具也罩不住了。",
                character_focus=["沈照", "顾行舟"],
                emotional_direction="旧友反目边缘的尖锐对峙，句句见血。",
                must_happen=["当面质问顾行舟关于船行管事勾结黑线捕头之事", "迫使顾行舟亮出真正底牌"],
                must_not_break=["维持顾行舟复杂而非脸谱化反派的质感"],
                consequences=["彻底厘清旧友立场", "可能逼出顾家另一半黑玉的下落"],
                risk_flags=["若真是顾行舟设局，沈照会直接落入圈套"],
                scene_visual_hint="微暗的沈家铺子堂屋，沈照满身雨气推门而入，与顾行舟隔柜相望",
            ),
            StoryChoiceOption(
                id="ch4_tail_follow_sleeve",
                title="紧咬暗云纹管事 · 提前突袭劫人",
                tone_tag="破局险招",
                hook_excerpt="不等子时，趁那暗云纹管事刚离茶寮，沈照抽出灯柄细刃，在无人渡巷拦住对方去路。",
                character_focus=["沈照"],
                emotional_direction="孤狼式的冷冽强攻，用快刀抢出苏晚关押地点。",
                must_happen=["在冷巷截住暗云纹管事", "从对方口中撬出苏晚下落或黑玉线索"],
                must_not_break=["打斗写实克制，符合原著尺度"],
                consequences=["最快抢占先机", "必定惊动黑线势力提前反扑"],
                risk_flags=["可能暴露自身行踪并受伤"],
                scene_visual_hint="无人青石冷巷雨幕中，灯柄细刃寒光一闪，两人身影在湿壁投下长影",
            ),
        ]

        root_node = StoryBranchNode(
            node_id="root",
            parent_id=None,
            chapter_number=2,
            title="原稿止步 · 义庄铜扣与捕头踹门（第1–2章）",
            branch_label="原著正史",
            text=source_text.strip(),
            summary="青石城夜雨中，沈家半块黑玉失窃。沈照在义庄查出‘顾’字铜扣并遇苏晚暗助；次日顾行舟揭示密诏与南渡口之约，刀鞘缠黑线的捕头随即踹开铺门。",
            status="root",
            source_run_id=source_run_id,
            choices=root_choices,
            media=StoryNodeMedia(
                image_url="/static/theater/scene-yizhuan.jpg",
                image_provider="builtin:nano-banana",
                image_status="ready",
                source_mode="builtin_asset",
            ),
        )

        node_warehouse = StoryBranchNode(
            node_id="node_ch3_warehouse",
            parent_id="root",
            chapter_number=3,
            title="旧货栈暗会",
            branch_label="稳健追查",
            choice_id="branch_warehouse",
            choice_title="旧货栈暗会 · 先保苏晚并审顾行舟",
            variant_index=1,
            text=showcase_excerpt.strip(),
            summary="雨停后三人在城西旧货栈秘会，围绕铜扣、城守司换防与南渡口暗号展开拉锯，为子时赴约埋下生死博弈。",
            status="completed",
            trust_status="pass",
            quality_summary=evaluation_summary,
            blind_summary="原创示范分岔 · 适合作为影游与盲测基准对照",
            source_run_id=source_run_id,
            choices=next_choices_warehouse,
            media=StoryNodeMedia(
                image_url="/static/theater/scene-warehouse.jpg",
                image_provider="builtin:nano-banana",
                image_status="ready",
                source_mode="builtin_asset",
            ),
            beats=[
                StoryVisualBeat(
                    beat_id="beat_wh_1",
                    label="第一幕 · 雨后旧货栈推门",
                    start_paragraph=0,
                    end_paragraph=5,
                    focus_characters=["沈照", "苏晚", "顾行舟"],
                    camera_note="中远景缓慢推镜：冷月照湿石板，虚掩木门透出豆大灯火",
                    audio_note="雨停屋檐滴水声、木门轻吱呀声",
                    media=StoryNodeMedia(
                        image_url="/static/theater/scene-warehouse.jpg",
                        image_provider="builtin:nano-banana",
                        image_status="ready",
                        source_mode="builtin_asset",
                    ),
                ),
                StoryVisualBeat(
                    beat_id="beat_wh_2",
                    label="第二幕 · 铜扣对峙与渡口伏笔",
                    start_paragraph=6,
                    end_paragraph=99,
                    focus_characters=["沈照", "顾行舟", "苏晚"],
                    camera_note="低机位特写：火光摇曳，镜头转向雾锁南渡口意象",
                    audio_note="低沉弦乐铺底、远处江雾风声",
                    media=StoryNodeMedia(
                        image_url="/static/theater/scene-ferry.jpg",
                        image_provider="builtin:nano-banana",
                        image_status="ready",
                        source_mode="builtin_asset",
                    ),
                ),
            ],
        )

        node_tail = StoryBranchNode(
            node_id="node_ch3_tail",
            parent_id="root",
            chapter_number=3,
            title="黑线捕头",
            branch_label="暗流试探 · 平行线",
            choice_id="branch_tail_captain",
            choice_title="反盯黑线捕头 · 顺藤摸出第三股势力",
            variant_index=1,
            text=tail_branch_text.strip(),
            summary="沈照交出旧账脱身并暗中尾随黑线捕头至荒茶寮，偷听到‘只认青火’暗号，却惊见接头人袖口绣着顾家船行暗云纹。",
            status="completed",
            trust_status="pass",
            quality_summary="平行世界线示范：保留原著冷峻短句与悬念钩子，与旧货栈线形成清晰分岔。",
            blind_summary="平行分支示范 · 可在分支树中与「旧货栈暗会」自由切换对照",
            source_run_id=source_run_id,
            choices=next_choices_tail,
            media=StoryNodeMedia(
                image_url="/static/theater/scene-tail.jpg",
                image_provider="builtin:nano-banana",
                image_status="ready",
                source_mode="builtin_asset",
            ),
            beats=[
                StoryVisualBeat(
                    beat_id="beat_tail_1",
                    label="第一幕 · 铺门交账脱身",
                    start_paragraph=0,
                    end_paragraph=6,
                    focus_characters=["沈照", "顾行舟"],
                    camera_note="室内侧逆光，铜扣与账册在柜面反光",
                    audio_note="马蹄雨声渐远，铁甲摩擦轻响",
                    media=StoryNodeMedia(
                        image_url="/static/theater/scene-yizhuan.jpg",
                        image_provider="builtin:nano-banana",
                        image_status="ready",
                        source_mode="builtin_asset",
                    ),
                ),
                StoryVisualBeat(
                    beat_id="beat_tail_2",
                    label="第二幕 · 荒茶寮偷听青火暗号",
                    start_paragraph=7,
                    end_paragraph=99,
                    focus_characters=["沈照"],
                    camera_note="窄巷屋檐前景窥视构图，半塌木门内炭盆火星微明",
                    audio_note="细雨敲瓦、沙哑低语、炭火噼啪",
                    media=StoryNodeMedia(
                        image_url="/static/theater/scene-tail.jpg",
                        image_provider="builtin:nano-banana",
                        image_status="ready",
                        source_mode="builtin_asset",
                    ),
                ),
            ],
        )

        return StoryTree(
            tree_id=tree_id,
            work_title=work_title,
            source_filename=source_filename,
            root_node_id="root",
            active_node_id="node_ch3_warehouse",
            visual_bible=visual_bible,
            nodes={
                "root": root_node,
                "node_ch3_warehouse": node_warehouse,
                "node_ch3_tail": node_tail,
            },
        )

    async def generate_next_choices(
        self,
        *,
        tree: StoryTree,
        parent_node_id: str,
        work_skill: WorkSkill | None = None,
        goal_hint: str = "",
        llm_service: LiteLLMService | None = None,
        model_name: str | None = None,
    ) -> list[StoryChoiceOption]:
        parent = tree.nodes.get(parent_node_id)
        if parent is None:
            raise ValueError(f"找不到分支节点：{parent_node_id}")

        fallback = _fallback_choices_for_node(
            work_title=tree.work_title,
            node=parent,
            work_skill=work_skill,
            goal_hint=goal_hint,
        )
        if llm_service is None or not model_name:
            parent.choices = fallback
            parent.updated_at = datetime.now(timezone.utc)
            return fallback

        recent_story = tree.export_path_text(parent_node_id)[-2600:]
        next_chapter = parent.chapter_number + 1
        characters = [
            f"{card.character_name}（{card.voice_summary}）"
            for card in (work_skill.character_voice_map[:6] if work_skill else [])
        ]
        threads = list(work_skill.open_threads[:6]) if work_skill else []
        prompt = (
            f"你是互动视觉小说与中文长篇续写导演。请为《{tree.work_title}》第 {next_chapter} 章设计 3 个差异明显的剧情分岔选项，"
            "让读者像玩互动影游/GALGAME一样挑选下一章走向。\n"
            "要求：\n"
            "1. 3 个选项分别对应不同张力：稳健追查、暗流试探、破局险招；\n"
            "2. 每个选项的 hook_excerpt 写 60–140 字贴合原著口吻的开篇试读/悬念钩子，不能写现代分析腔；\n"
            "3. scene_visual_hint 用一句中文画面描述写出该分支最具电影感的关键镜头（人物动作、光影、环境），方便生图；\n"
            "4. 必须严格承接上文最后一个未完成动作或悬念，不违背硬事实。\n\n"
            f"[作品人物]\n{characters}\n\n"
            f"[未收束伏笔]\n{threads}\n\n"
            f"[作者附加意图]\n{goal_hint or '无特定附加要求'}\n\n"
            f"[截至当前的最新正文末尾]\n{recent_story}"
        )
        try:
            bundle = await llm_service.complete_structured(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                response_model=_GeneratedChoiceBundle,
                temperature=0.5,
                operation="story_tree_next_choices",
            )
            prefix = f"ch{next_chapter}_{uuid.uuid4().hex[:6]}"
            choices = [
                StoryChoiceOption(
                    id=item.id.strip() or f"{prefix}_{idx + 1}",
                    title=item.title.strip(),
                    tone_tag=item.tone_tag.strip() or _TONE_TAGS[idx % len(_TONE_TAGS)],
                    hook_excerpt=item.hook_excerpt.strip(),
                    character_focus=[c.strip() for c in item.character_focus if c.strip()],
                    emotional_direction=item.emotional_direction.strip(),
                    must_happen=[m.strip() for m in item.must_happen if m.strip()],
                    must_not_break=[m.strip() for m in item.must_not_break if m.strip()],
                    consequences=[c.strip() for c in item.consequences if c.strip()],
                    risk_flags=[r.strip() for r in item.risk_flags if r.strip()],
                    scene_visual_hint=item.scene_visual_hint.strip(),
                )
                for idx, item in enumerate(bundle.choices)
            ]
        except Exception:
            choices = fallback

        parent.choices = choices
        parent.updated_at = datetime.now(timezone.utc)
        return choices

    def create_pending_branch_node(
        self,
        *,
        tree: StoryTree,
        parent_node_id: str,
        choice: StoryChoiceOption,
        source_run_id: str | None = None,
    ) -> StoryBranchNode:
        parent = tree.nodes.get(parent_node_id)
        if parent is None:
            raise ValueError(f"找不到父节点：{parent_node_id}")

        next_chapter = parent.chapter_number + 1
        existing_same_choice = [
            node
            for node in tree.nodes.values()
            if node.parent_id == parent_node_id and node.choice_id == choice.id
        ]
        variant_index = len(existing_same_choice) + 1
        node_id = f"node_ch{next_chapter}_{uuid.uuid4().hex[:8]}"
        branch_label = choice.tone_tag or "剧情分支"
        if variant_index > 1:
            branch_label = f"{branch_label} · 候选 {variant_index}"

        node = StoryBranchNode(
            node_id=node_id,
            parent_id=parent_node_id,
            chapter_number=next_chapter,
            title=choice.title,
            branch_label=branch_label,
            choice_id=choice.id,
            choice_title=choice.title,
            variant_index=variant_index,
            text="",
            summary=choice.hook_excerpt or f"正在按「{choice.title}」生成第{next_chapter}章…",
            status="generating",
            source_run_id=source_run_id,
            media=StoryNodeMedia(),
        )
        tree.nodes[node_id] = node
        if node_id not in choice.child_node_ids:
            choice.child_node_ids.append(node_id)
        tree.updated_at = datetime.now(timezone.utc)
        return node

    def complete_branch_node(
        self,
        *,
        tree: StoryTree,
        node_id: str,
        text: str,
        title: str | None = None,
        status: str = "completed",
        trust_status: str | None = None,
        quality_summary: str = "",
        blind_summary: str = "",
        next_choices: list[StoryChoiceOption] | None = None,
        activate: bool = True,
    ) -> StoryBranchNode:
        node = tree.nodes.get(node_id)
        if node is None:
            raise ValueError(f"找不到分支节点：{node_id}")
        normalized_status = (
            "completed_with_warnings"
            if status in {"completed_with_warnings", "warning"}
            else ("failed" if status == "failed" else "completed")
        )
        node.text = text.strip()
        if title and title.strip():
            node.title = title.strip()
        node.summary = _summarize_text(node.text, limit=130)
        node.status = normalized_status  # type: ignore[assignment]
        if trust_status in {"pass", "warning", "fail", "not_ready"}:
            node.trust_status = trust_status  # type: ignore[assignment]
        node.quality_summary = quality_summary
        node.blind_summary = blind_summary
        node.error_message = None
        if next_choices is not None:
            node.choices = next_choices
        node.updated_at = datetime.now(timezone.utc)
        if activate:
            tree.active_node_id = node_id
        tree.updated_at = datetime.now(timezone.utc)
        return node

    def fail_branch_node(
        self,
        *,
        tree: StoryTree,
        node_id: str,
        error_message: str,
        candidate_text: str | None = None,
    ) -> StoryBranchNode:
        node = tree.nodes.get(node_id)
        if node is None:
            raise ValueError(f"找不到分支节点：{node_id}")
        node.status = "failed"
        node.error_message = error_message
        if candidate_text and candidate_text.strip():
            node.text = candidate_text.strip()
            node.summary = _summarize_text(candidate_text, limit=130)
        node.updated_at = datetime.now(timezone.utc)
        tree.updated_at = datetime.now(timezone.utc)
        return node

    def activate_node(self, tree: StoryTree, node_id: str) -> StoryBranchNode:
        node = tree.nodes.get(node_id)
        if node is None:
            raise ValueError(f"找不到分支节点：{node_id}")
        tree.active_node_id = node_id
        tree.updated_at = datetime.now(timezone.utc)
        return node

    def update_visual_bible(self, tree: StoryTree, visual_bible: VisualBible) -> VisualBible:
        updated = visual_bible.model_copy(update={"updated_at": datetime.now(timezone.utc)})
        tree.visual_bible = updated
        tree.updated_at = datetime.now(timezone.utc)
        return updated

    def auto_split_beats(
        self,
        *,
        tree: StoryTree,
        node_id: str,
        beat_count: int = 3,
    ) -> list[StoryVisualBeat]:
        node = tree.nodes.get(node_id)
        if node is None:
            raise ValueError(f"找不到节点：{node_id}")
        paragraphs = [line.strip() for line in re.split(r"\r?\n\s*\r?\n|\r?\n", node.text or "") if line.strip()]
        if not paragraphs:
            return []
        count = max(1, min(beat_count, len(paragraphs), 4))
        step = max(1, len(paragraphs) // count)
        anchors = [item.name for item in tree.visual_bible.character_anchors]
        camera_presets = (
            "建立全景缓慢推镜，定调光影与空间氛围",
            "中近景切入人物神情与物件细节，强化对白张力",
            "低机位推进特写，压迫感上升、落于关键悬念",
            "慢速拉镜留白，为章末抉择制造呼吸感",
        )
        audio_presets = (
            "轻柔环境底噪与空间回响",
            "衣袂微动、器物轻响与克制呼吸",
            "低频弦乐暗涌与紧张寂静",
            "余韵渐弱，等待下一幕转场",
        )
        beats: list[StoryVisualBeat] = []
        for idx in range(count):
            start = idx * step
            end = len(paragraphs) - 1 if idx == count - 1 else min(len(paragraphs) - 1, (idx + 1) * step - 1)
            chunk = "\n".join(paragraphs[start : end + 1])
            present = [name for name in anchors if name in chunk][:3]
            beats.append(
                StoryVisualBeat(
                    beat_id=f"beat_{node_id}_{idx + 1}",
                    label=f"第 {idx + 1} 幕 · {_summarize_text(paragraphs[start], limit=16)}",
                    start_paragraph=start,
                    end_paragraph=end,
                    focus_characters=present or anchors[:2],
                    camera_note=camera_presets[idx % len(camera_presets)],
                    audio_note=audio_presets[idx % len(audio_presets)],
                    media=node.media.model_copy(deep=True) if idx == 0 and node.media.image_url else StoryNodeMedia(),
                )
            )
        node.beats = beats
        node.updated_at = datetime.now(timezone.utc)
        tree.updated_at = datetime.now(timezone.utc)
        return beats

    def count_tree_chinese_chars(self, tree: StoryTree) -> int:
        return _chinese_char_count(tree.export_active_path_text())
