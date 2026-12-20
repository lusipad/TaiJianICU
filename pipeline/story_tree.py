from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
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
    StoryClueItem,
    StoryNodeMedia,
    StoryRelationshipState,
    StoryTree,
    StoryVisualBeat,
    VisualBible,
)
from pipeline.revival import ChapterSplitter, _chinese_char_count
from pipeline.sample_theater_script import build_rainy_night_complete_tree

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
        initial_relationships = [
            StoryRelationshipState(
                character_name=card.character_name,
                role_tag="核心人物",
                trust=0,
                tension=4,
                mood="初始状态",
                note=(card.voice_summary or "")[:48],
            )
            for card in (work_skill.character_voice_map[:4] if work_skill else [])
        ]
        initial_clues = [
            StoryClueItem(
                clue_id=f"thread_{idx + 1}",
                name=thread.split(":", 1)[0].strip()[:18] or f"线索 {idx + 1}",
                category="隐秘",
                summary=thread.strip(),
                acquired_at_node="root",
                is_key=(idx < 2),
            )
            for idx, thread in enumerate(work_skill.open_threads[:5] if work_skill else [])
        ]
        root_node = StoryBranchNode(
            node_id="root",
            parent_id=None,
            chapter_number=root_chapter_number,
            title=f"原稿止步（共 {root_chapter_number} 章）" if root_chapter_number else "原稿起点",
            chapter_subtitle=f"《{work_title}》原著起点",
            branch_label="原著正史",
            text=source_text.strip(),
            summary=_summarize_text(source_text[-360:] if source_text else "", limit=130),
            status="root",
            source_run_id=source_run_id,
            relationships=initial_relationships,
            clues=initial_clues,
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
                chapter_subtitle=f"第 {chapter_num} 章 · {chosen_option.tone_tag if chosen_option else '续写'}",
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
                relationships=[item.model_copy(deep=True) for item in initial_relationships],
                clues=[item.model_copy(deep=True) for item in initial_clues],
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
        return build_rainy_night_complete_tree(
            tree_id=tree_id,
            source_filename=source_filename,
            source_text=source_text,
            showcase_excerpt=showcase_excerpt,
            evaluation_summary=evaluation_summary,
            source_run_id=source_run_id,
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
        flags: set[str] | None = None,
    ) -> list[StoryChoiceOption]:
        parent = tree.nodes.get(parent_node_id)
        if parent is None:
            raise ValueError(f"找不到分支节点：{parent_node_id}")

        # Refresh suggestions without orphaning scenes already written for a fate tree.
        written = [c for c in parent.choices if c.child_node_ids] if tree.fate_flags else []
        fallback = _fallback_choices_for_node(
            work_title=tree.work_title,
            node=parent.for_flags(flags or set()),
            work_skill=work_skill,
            goal_hint=goal_hint,
        )
        if llm_service is None or not model_name:
            parent.choices = written + fallback
            parent.updated_at = datetime.now(timezone.utc)
            return fallback

        recent_story = tree.export_path_text(parent_node_id, flags=flags)[-2600:]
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

        parent.choices = written + choices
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
            chapter_subtitle=f"第 {next_chapter} 章 · {branch_label}",
            branch_label=branch_label,
            choice_id=choice.id,
            choice_title=choice.title,
            variant_index=variant_index,
            text="",
            summary=choice.hook_excerpt or f"正在按「{choice.title}」生成第{next_chapter}章…",
            ambience_preset=parent.ambience_preset,
            status="generating",
            source_run_id=source_run_id,
            relationships=[item.model_copy(deep=True) for item in parent.relationships],
            clues=[item.model_copy(deep=True) for item in parent.clues],
            consequence_notices=list(choice.stat_effects),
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

    def add_free_action_choice(
        self,
        *,
        tree: StoryTree,
        parent_node_id: str,
        action_text: str,
        title: str = "",
    ) -> StoryChoiceOption:
        parent = tree.nodes.get(parent_node_id)
        if parent is None:
            raise ValueError(f"找不到父节点：{parent_node_id}")
        cleaned = action_text.strip()
        if not cleaned:
            raise ValueError("请输入你的自由行动描述。")
        short_title = title.strip() or _summarize_text(cleaned, limit=18)
        choice = StoryChoiceOption(
            id=f"free_{parent.chapter_number + 1}_{uuid.uuid4().hex[:6]}",
            title=f"自由行动 · {short_title}",
            tone_tag="自由破局",
            hook_excerpt=cleaned,
            character_focus=[a.name for a in tree.visual_bible.character_anchors[:2]],
            emotional_direction="由玩家/作者亲手指定的自由行动分支，严格贴合原著声口自然演绎其后果。",
            must_happen=[cleaned],
            consequences=["开辟自定义世界线", "人物关系将按你的行动实时偏移"],
            stat_effects=[f"自定义行动：{short_title}"],
            is_custom_action=True,
        )
        parent.choices.append(choice)
        parent.updated_at = datetime.now(timezone.utc)
        tree.updated_at = datetime.now(timezone.utc)
        return choice

    def update_node_text(
        self,
        *,
        tree: StoryTree,
        node_id: str,
        new_text: str,
        new_title: str | None = None,
        edition_flags: list[str] | None = None,
    ) -> StoryBranchNode:
        node = tree.nodes.get(node_id)
        if node is None:
            raise ValueError(f"找不到分支节点：{node_id}")
        cleaned = new_text.strip()
        if not cleaned:
            raise ValueError("章节正文不能为空。")
        target = node.edit_target(edition_flags)
        target.text = cleaned
        if new_title and new_title.strip():
            target.title = new_title.strip()
        target.summary = _summarize_text(cleaned, limit=130)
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
        edition_flags: list[str] | None = None,
    ) -> list[StoryVisualBeat]:
        node = tree.nodes.get(node_id)
        if node is None:
            raise ValueError(f"找不到节点：{node_id}")
        target = node.edit_target(edition_flags)
        paragraphs = [line.strip() for line in re.split(r"\r?\n\s*\r?\n|\r?\n", target.text or "") if line.strip()]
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
                    media=target.media.model_copy(deep=True) if idx == 0 and target.media.image_url else StoryNodeMedia(),
                )
            )
        target.beats = beats
        node.updated_at = datetime.now(timezone.utc)
        tree.updated_at = datetime.now(timezone.utc)
        return beats

    def count_tree_chinese_chars(self, tree: StoryTree) -> int:
        return _chinese_char_count(tree.export_active_path_text())
