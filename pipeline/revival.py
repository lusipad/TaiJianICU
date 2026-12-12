from __future__ import annotations

import hashlib
import json
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median
from typing import Any

from config.settings import AppSettings, render_prompt
from core.llm.litellm_client import LiteLLMService
from core.models.arc_outline import ArcOutline
from core.models.lorebook import LorebookBundle
from core.models.revival import (
    BlindChallenge,
    BlindChallengeExcerpt,
    BlindJudgeDecision,
    BlindJudgeReport,
    BlindJudgeRound,
    CharacterVoiceRule,
    CleanProseGateResult,
    CleanProseHit,
    DirectorArcOption,
    DirectorArcOptions,
    DirectorIntentTranslation,
    RevivalDiagnosis,
    RevivalChapter,
    RevivalStyleBible,
    RevivalTrustCheck,
    RevivalTrustReport,
    RevivalWorkspaceArtifacts,
    StyleMetrics,
    WorkSkill,
    WorkSkillEvidenceRef,
)
from core.models.style_profile import ExtractionSnapshot
from core.models.world_model import WorldModel


_CHINESE_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_SENTENCE_RE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")
_CHAPTER_HEADING_RE = re.compile(
    r"^[ \t　]*(?:#{1,6}[ \t]*)?第([一二三四五六七八九十百千万〇零两\d]+)[章节回](?:[ \t　]+([^\r\n]*)|[ \t　]*\r?$)",
    re.M,
)

MODERN_FORBIDDEN_WORDS = [
    "心理压力",
    "关系变化",
    "信息反转",
    "情绪价值",
    "创伤",
    "压迫感",
    "安全感",
    "自我认同",
    "边界感",
    "原生家庭",
    "精神崩塌",
    "压迫机制",
    "家庭暴力",
    "权力结构",
    "核心伏笔",
    "主线推进",
    "人物弧光",
]

_SIMPLIFIED_MARKERS = set("这为来个门们说时过后")
_TRADITIONAL_MARKERS = set("這為來個門們說時過後")


@dataclass(frozen=True)
class ForbiddenPattern:
    code: str
    label: str
    pattern: re.Pattern[str]


def _chinese_char_count(text: str) -> int:
    return len(_CHINESE_CHAR_RE.findall(text))


def _take_chinese_chars(text: str, target_chars: int) -> tuple[str, int]:
    target_chars = max(1, target_chars)
    excerpt_chars: list[str] = []
    chinese_count = 0
    for char in text:
        excerpt_chars.append(char)
        if _CHINESE_CHAR_RE.match(char):
            chinese_count += 1
        if chinese_count >= target_chars:
            break
    return "".join(excerpt_chars).strip(), chinese_count


def _chinese_numeral_to_int(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    digits = {
        "零": 0,
        "〇": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    units = {"十": 10, "百": 100, "千": 1000, "万": 10000}
    if value and all(char in digits for char in value):
        return int("".join(str(digits[char]) for char in value))
    total = 0
    section = 0
    number = 0
    for char in value:
        if char in digits:
            number = digits[char]
        elif char in units:
            unit = units[char]
            if unit == 10000:
                section = (section + number) * unit
                total += section
                section = 0
            else:
                section += (number or 1) * unit
            number = 0
        else:
            return None
    return total + section + number


class ChapterSplitter:
    def split(self, source_text: str) -> list[RevivalChapter]:
        matches = list(_CHAPTER_HEADING_RE.finditer(source_text))
        if not matches:
            return [
                RevivalChapter(
                    chapter_number=1,
                    title="全文",
                    text=source_text.strip(),
                    start_char=0,
                    end_char=len(source_text),
                )
            ]

        chapters: list[RevivalChapter] = []
        for index, match in enumerate(matches):
            next_start = matches[index + 1].start() if index + 1 < len(matches) else len(source_text)
            body = source_text[match.end() : next_start].strip()
            heading_title = (match.group(2) or "").strip()
            chapters.append(
                RevivalChapter(
                    chapter_number=_chinese_numeral_to_int(match.group(1)) or None,
                    title=heading_title,
                    text=body,
                    start_char=match.start(),
                    end_char=next_start,
                )
            )
        return self._dedupe_adjacent_headings(chapters)

    @staticmethod
    def _dedupe_adjacent_headings(chapters: list[RevivalChapter]) -> list[RevivalChapter]:
        deduped: list[RevivalChapter] = []
        for chapter in chapters:
            previous = deduped[-1] if deduped else None
            if (
                previous is not None
                and previous.chapter_number == chapter.chapter_number
                and previous.title == chapter.title
            ):
                deduped[-1] = chapter
                continue
            deduped.append(chapter)
        return deduped


class StyleBibleBuilder:
    def build(
        self,
        source_text: str,
        *,
        work_title: str | None = None,
        character_names: list[str] | None = None,
    ) -> RevivalStyleBible:
        metrics = self.measure(source_text)
        patterns = [
            item
            for item in ["且说", "却说", "话说", "谁知", "原来", "一面", "不觉", "说着"]
            if item in source_text
        ]
        names = character_names or self._infer_character_names(source_text)
        return RevivalStyleBible(
            generated_at=datetime.now(timezone.utc),
            work_title=work_title,
            narrative_patterns=patterns,
            style_metrics=metrics,
            forbidden_words=MODERN_FORBIDDEN_WORDS,
            character_voice_cards=[
                CharacterVoiceRule(character_name=name, voice_summary="待人工校准")
                for name in names
            ],
        )

    def measure(self, text: str) -> StyleMetrics:
        chinese_count = _chinese_char_count(text)
        sentences = [
            sentence
            for sentence in _SENTENCE_RE.findall(text)
            if _chinese_char_count(sentence) > 0
        ]
        avg_sentence_length = (
            sum(_chinese_char_count(sentence) for sentence in sentences) / len(sentences)
            if sentences
            else 0.0
        )
        dialogue_chars = sum(
            _chinese_char_count(match.group(0))
            for match in re.finditer(r"[“「『][^”」』]{1,400}[”」』]", text)
        )
        density = {
            word: (text.count(word) / chinese_count if chinese_count else 0.0)
            for word in ["的", "了", "着", "这", "是"]
        }
        return StyleMetrics(
            chinese_char_count=chinese_count,
            avg_sentence_length=round(avg_sentence_length, 2),
            dialogue_ratio=round(dialogue_chars / chinese_count, 4) if chinese_count else 0.0,
            function_word_density=density,
        )

    @staticmethod
    def _infer_character_names(source_text: str) -> list[str]:
        known_names = ["宝玉", "黛玉", "宝钗", "袭人", "王夫人", "凤姐", "迎春", "香菱"]
        return [name for name in known_names if name in source_text]


class RevivalWorkspaceBuilder:
    def __init__(
        self,
        chapter_splitter: ChapterSplitter | None = None,
        style_bible_builder: StyleBibleBuilder | None = None,
    ):
        self.chapter_splitter = chapter_splitter or ChapterSplitter()
        self.style_bible_builder = style_bible_builder or StyleBibleBuilder()

    def build(
        self,
        source_text: str,
        *,
        source_digest: str | None = None,
        work_title: str | None = None,
        character_names: list[str] | None = None,
    ) -> RevivalWorkspaceArtifacts:
        digest = source_digest or hashlib.sha256(source_text.encode("utf-8")).hexdigest()
        chapters = self.chapter_splitter.split(source_text)
        style_bible = self.style_bible_builder.build(
            source_text,
            work_title=work_title,
            character_names=character_names,
        )
        return RevivalWorkspaceArtifacts(
            source_digest=digest,
            chapters=chapters,
            style_bible=style_bible,
            forbidden_words=style_bible.forbidden_words,
        )


class CleanProseGate:
    def __init__(
        self,
        min_chinese_chars: int = 0,
        *,
        forbidden_words: list[str] | None = None,
        style_metrics: StyleMetrics | None = None,
    ):
        self.min_chinese_chars = max(0, min_chinese_chars)
        self.forbidden_words = forbidden_words or MODERN_FORBIDDEN_WORDS
        self.style_metrics = style_metrics
        self._patterns = [
            ForbiddenPattern("rewrite_note", "改写说明", re.compile(r"改写说明")),
            ForbiddenPattern("creation_note", "创作说明", re.compile(r"创作说明")),
            ForbiddenPattern("continuation_note", "续写说明", re.compile(r"续写说明")),
            ForbiddenPattern("polish_note", "优化说明", re.compile(r"优化说明")),
            ForbiddenPattern("model_note", "模型附注", re.compile(r"模型附注")),
            ForbiddenPattern("offer_more", "如果您需要", re.compile(r"如果[你您]需要")),
            ForbiddenPattern("can_continue", "我可以继续", re.compile(r"我可以继续")),
            ForbiddenPattern("ai_disclaimer", "AI 身份说明", re.compile(r"作为\s*(?:AI|人工智能|一个\s*AI)", re.I)),
            ForbiddenPattern("here_is", "以下是", re.compile(r"^\s*以下是", re.M)),
            ForbiddenPattern("summary_heading", "总结标题", re.compile(r"^\s*总结\s*[:：]", re.M)),
            ForbiddenPattern("explanation_heading", "说明标题", re.compile(r"^\s*说明\s*[:：]", re.M)),
            ForbiddenPattern("markdown_fence", "Markdown 代码块", re.compile(r"```")),
            ForbiddenPattern("chapter_meta", "章节元叙述", re.compile(r"(?:本章|这一章|上文|下文).{0,16}(?:推进|照应|主题|伏笔|剧情)")),
            ForbiddenPattern("theme_explanation", "主题阐释句", re.compile(r"(?:体现|说明|揭示|象征着).{0,24}(?:主题|命运|压迫|结构|伏笔|弧光)")),
            ForbiddenPattern("analysis_tone", "分析腔", re.compile(r"(?:人物命运|精神崩塌|压迫机制|权力结构|主线推进|人物弧光)")),
        ]

    def check(self, text: str) -> CleanProseGateResult:
        hits = [
            CleanProseHit(
                code=item.code,
                label=item.label,
                excerpt=self._excerpt(text, match.start(), match.end()),
            )
            for item in self._patterns
            for match in item.pattern.finditer(text)
        ]
        hits.extend(self._forbidden_word_hits(text))
        chinese_char_count = _chinese_char_count(text)
        if self._has_simplified_traditional_mix(text):
            hits.append(
                CleanProseHit(
                    code="script_mixed",
                    label="繁简混杂",
                    excerpt=self._first_chars(text, 40),
                )
            )
        if self.min_chinese_chars and chinese_char_count < self.min_chinese_chars:
            hits.append(
                CleanProseHit(
                    code="too_short",
                    label="正文过短",
                    excerpt=f"{chinese_char_count}/{self.min_chinese_chars}",
                )
            )
        if self.style_metrics and chinese_char_count >= 80:
            hits.extend(self._metric_hits(text))
        return CleanProseGateResult(
            status="fail" if hits else "pass",
            chinese_char_count=chinese_char_count,
            hits=hits,
        )

    @staticmethod
    def _excerpt(text: str, start: int, end: int) -> str:
        excerpt_start = max(0, start - 20)
        excerpt_end = min(len(text), end + 20)
        return text[excerpt_start:excerpt_end].replace("\n", "\\n")

    def _forbidden_word_hits(self, text: str) -> list[CleanProseHit]:
        hits: list[CleanProseHit] = []
        for word in self.forbidden_words:
            if not word or word not in text:
                continue
            index = text.index(word)
            hits.append(
                CleanProseHit(
                    code="modern_word",
                    label=f"现代抽象词：{word}",
                    excerpt=self._excerpt(text, index, index + len(word)),
                )
            )
        return hits

    def _metric_hits(self, text: str) -> list[CleanProseHit]:
        current = StyleBibleBuilder().measure(text)
        expected = self.style_metrics
        if expected is None:
            return []
        hits: list[CleanProseHit] = []
        if expected.avg_sentence_length > 0:
            ratio = current.avg_sentence_length / expected.avg_sentence_length
            if ratio > 2.5 or ratio < 0.35:
                hits.append(
                    CleanProseHit(
                        code="avg_sentence_length_drift",
                        label="平均句长偏离原文",
                        excerpt=(
                            f"{current.avg_sentence_length:.2f}/"
                            f"{expected.avg_sentence_length:.2f}"
                        ),
                    )
                )
        if abs(current.dialogue_ratio - expected.dialogue_ratio) > 0.35:
            hits.append(
                CleanProseHit(
                    code="dialogue_ratio_drift",
                    label="对白比例偏离原文",
                    excerpt=f"{current.dialogue_ratio:.4f}/{expected.dialogue_ratio:.4f}",
                )
            )
        for word, expected_density in expected.function_word_density.items():
            current_density = current.function_word_density.get(word, 0.0)
            if abs(current_density - expected_density) > max(0.06, expected_density * 4):
                hits.append(
                    CleanProseHit(
                        code="function_word_density_drift",
                        label=f"虚词密度偏离：{word}",
                        excerpt=f"{current_density:.4f}/{expected_density:.4f}",
                    )
                )
                break
        return hits

    @staticmethod
    def _has_simplified_traditional_mix(text: str) -> bool:
        return bool(_SIMPLIFIED_MARKERS & set(text)) and bool(_TRADITIONAL_MARKERS & set(text))

    @staticmethod
    def _first_chars(text: str, count: int) -> str:
        return text[:count].replace("\n", "\\n")


class SourceVoiceGate:
    _EXPLANATORY_PHRASES = [
        "像是",
        "说不清",
        "说不清道不明",
        "一步一步变成现实",
        "这现实",
        "命运",
        "象征",
        "主题",
        "结构",
    ]

    def __init__(
        self,
        *,
        min_chinese_chars: int,
        style_metrics: StyleMetrics,
        forbidden_words: list[str] | None = None,
    ):
        self.min_chinese_chars = max(0, min_chinese_chars)
        self.clean_gate = CleanProseGate(
            min_chinese_chars=self.min_chinese_chars,
            forbidden_words=forbidden_words,
            style_metrics=style_metrics,
        )

    @classmethod
    def from_source_text(cls, source_text: str) -> SourceVoiceGate:
        chapters = [
            chapter.text
            for chapter in ChapterSplitter().split(source_text)
            if _chinese_char_count(chapter.text) >= 200
        ]
        if not chapters:
            return cls(
                min_chinese_chars=0,
                style_metrics=StyleBibleBuilder().measure(source_text),
            )
        chapter_lengths = [_chinese_char_count(text) for text in chapters]
        min_chinese_chars = int(median(chapter_lengths) * 0.7)
        return cls(
            min_chinese_chars=min_chinese_chars,
            style_metrics=StyleBibleBuilder().measure("\n".join(chapters)),
        )

    def check(self, text: str) -> CleanProseGateResult:
        result = self.clean_gate.check(text)
        hits = [
            hit.model_copy(
                update={
                    "code": "source_baseline_too_short",
                    "label": "低于源文本章节长度基线",
                }
            )
            if hit.code == "too_short"
            else hit
            for hit in result.hits
        ]
        explanatory_count = sum(text.count(phrase) for phrase in self._EXPLANATORY_PHRASES)
        chinese_count = _chinese_char_count(text)
        if chinese_count and explanatory_count / chinese_count > 0.004:
            hits.append(
                CleanProseHit(
                    code="explanatory_prose_drift",
                    label="解释性抒情腔偏离源文本",
                    excerpt=f"{explanatory_count}/{chinese_count}",
                )
            )
        return result.model_copy(
            update={
                "status": "fail" if hits else "pass",
                "hits": hits,
            }
        )


def digest_payload(payload: object) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class WorkSkillBuilder:
    def build(
        self,
        *,
        snapshot: ExtractionSnapshot,
        world_model: WorldModel,
        lorebook: LorebookBundle,
        source_digest: str,
    ) -> WorkSkill:
        style = snapshot.style_profile
        story = snapshot.story_state
        voice_rules = [
            item
            for item in [
                f"叙事人称：{style.narrative_person}",
                f"整体语气：{'、'.join(style.tone_keywords)}" if style.tone_keywords else "",
                style.summary,
                f"对白风格：{style.dialogue_style}" if style.dialogue_style else "",
            ]
            if item
        ]
        rhythm_rules = [
            item
            for item in [
                f"节奏：{style.pacing}",
                style.sentence_rhythm,
                *style.signature_devices,
            ]
            if item
        ]
        character_voice_map = [
            CharacterVoiceRule(
                character_name=item.name,
                voice_summary=item.speech_style or item.last_known_state,
                diction_rules=item.personality_traits,
                taboo_moves=[],
            )
            for item in story.main_characters
            if item.name.strip()
        ]
        evidence_refs = [
            WorkSkillEvidenceRef(source=entry.entry_id, note=entry.title)
            for entry in lorebook.entries[:8]
        ]
        world_rules = list(
            dict.fromkeys(
                item
                for item in [*story.world_rules, *world_model.power_system_rules]
                if item
            )
        )
        return WorkSkill(
            source_digest=source_digest,
            generated_at=datetime.now(timezone.utc),
            work_title=story.title or world_model.title,
            voice_rules=voice_rules,
            rhythm_rules=rhythm_rules,
            character_voice_map=character_voice_map,
            world_rules=world_rules,
            open_threads=[
                f"{thread.id}: {thread.description}"
                for thread in story.unresolved_threads
                if thread.status != "closed"
            ],
            forbidden_moves=style.taboo_patterns,
            evidence_refs=evidence_refs,
        )


class RevivalArcPlanner:
    def plan_options(
        self,
        *,
        work_skill: WorkSkill,
        snapshot: ExtractionSnapshot,
        world_model: WorldModel,
        arc_outline: ArcOutline,
    ) -> DirectorArcOptions:
        story = snapshot.story_state
        main_character = story.main_characters[0].name if story.main_characters else "主角"
        focus_thread = next(
            (thread.description for thread in story.unresolved_threads if thread.status != "closed"),
            arc_outline.arc_goal or story.summary or "推进主线冲突",
        )
        active_conflict = next(iter(story.active_conflicts), arc_outline.arc_goal or focus_thread)
        relationship = next(
            (item for item in story.major_relationships if main_character in item),
            active_conflict,
        )
        hard_rules = work_skill.forbidden_moves[:3] or story.world_rules[:3]
        options = [
            DirectorArcOption(
                id="arc_conservative",
                title="追查伏笔",
                character_focus=[main_character],
                emotional_direction=f"让{main_character}从眼前的细节追出一条线索，暂缓揭开全貌。",
                must_happen=[focus_thread],
                must_not_break=hard_rules,
                consequences=["读感最稳", "爆点较克制", "适合先验证作者节奏"],
                risk_flags=["情节推进较慢"],
            ),
            DirectorArcOption(
                id="arc_emotional",
                title="试探关系",
                character_focus=[main_character],
                emotional_direction=f"让{main_character}以一次试探确认对方的立场，把疑问留在行动里。",
                must_happen=[relationship],
                must_not_break=hard_rules,
                consequences=["人物张力更强", "更容易看出角色声口", "需要避免情绪过满"],
                risk_flags=["可能比原书更用力"],
            ),
            DirectorArcOption(
                id="arc_pressure_turn",
                title="逼出选择",
                character_focus=[main_character],
                emotional_direction=f"让{main_character}在冲突中作出选择，写出这一选择的代价。",
                must_happen=[active_conflict],
                must_not_break=hard_rules,
                consequences=["冲突推进更快", "人物选择会影响后续章节"],
                risk_flags=["可能偏离原书慢热节奏"],
            ),
        ]
        return DirectorArcOptions(
            generated_at=datetime.now(timezone.utc),
            options=options,
        )


class DirectorIntentInternalizer:
    def __init__(
        self,
        settings: AppSettings,
        llm_service: LiteLLMService,
    ):
        self.settings = settings
        self.llm_service = llm_service

    async def internalize(
        self,
        *,
        raw_intent: str = "",
        work_skill: WorkSkill | None = None,
        selected_option: DirectorArcOption | None = None,
        director_notes: str = "",
    ) -> DirectorIntentTranslation:
        prompt = render_prompt(
            "revival/director_intent_internalize.txt",
            raw_intent=raw_intent.strip(),
            director_notes=director_notes.strip(),
            arc_option=selected_option.model_dump(mode="json") if selected_option else None,
            work_skill=work_skill.model_dump(mode="json") if work_skill else None,
            forbidden_words=MODERN_FORBIDDEN_WORDS,
        )
        try:
            translation = await self.llm_service.complete_structured(
                model=self.settings.models.plot_model,
                messages=[{"role": "user", "content": prompt}],
                response_model=DirectorIntentTranslation,
                temperature=0.2,
                max_tokens=1400,
                operation="revival_director_intent_internalize",
            )
            assert isinstance(translation, DirectorIntentTranslation)
            normalized = self._normalize_generated(
                translation,
                raw_intent=raw_intent,
                work_skill=work_skill,
            )
            if not normalized.internalized_actions and not normalized.scene_constraints:
                raise ValueError("director intent internalizer returned empty constraints")
            return normalized
        except Exception as error:
            return self.fallback(
                raw_intent=raw_intent,
                work_skill=work_skill,
                selected_option=selected_option,
                director_notes=director_notes,
                warning=f"LLM 导演翻译失败，已使用规则兜底：{error}",
            )

    @classmethod
    def fallback(
        cls,
        *,
        raw_intent: str = "",
        work_skill: WorkSkill | None = None,
        selected_option: DirectorArcOption | None = None,
        director_notes: str = "",
        warning: str = "使用规则化导演翻译兜底。",
    ) -> DirectorIntentTranslation:
        merged = "；".join(item for item in [raw_intent.strip(), director_notes.strip()] if item)
        cleaned = cls._clean_modern_terms(merged) or "保持原书断点、人物声口和叙事节奏。"
        action_seed = selected_option.must_happen if selected_option else []
        internalized_actions = list(dict.fromkeys([*action_seed, f"用场面动作表现：{cleaned}"]))
        scene_constraints = list(
            dict.fromkeys(
                [
                    *(selected_option.must_not_break if selected_option else []),
                    "只写可被人物看见、听见或做出的事，不写创作意图解释。",
                ]
            )
        )
        return DirectorIntentTranslation(
            raw_intent=raw_intent.strip(),
            internalized_actions=[cls._clean_modern_terms(item) for item in internalized_actions if item],
            scene_constraints=[cls._clean_modern_terms(item) for item in scene_constraints if item],
            forbidden_leaks=cls._detected_modern_terms(merged),
            style_register=(work_skill.voice_rules[:3] if work_skill else []),
            status="fallback",
            warnings=[warning],
        )

    @classmethod
    def mark_user_edited(cls, translation: DirectorIntentTranslation) -> DirectorIntentTranslation:
        return translation.model_copy(update={"status": "user_edited"})

    @classmethod
    def _normalize_generated(
        cls,
        translation: DirectorIntentTranslation,
        *,
        raw_intent: str,
        work_skill: WorkSkill | None,
    ) -> DirectorIntentTranslation:
        cleaned_actions = [cls._clean_modern_terms(item) for item in translation.internalized_actions if item]
        cleaned_constraints = [cls._clean_modern_terms(item) for item in translation.scene_constraints if item]
        leak_hits = cls._detected_modern_terms(
            "\n".join([*translation.internalized_actions, *translation.scene_constraints])
        )
        warnings = list(translation.warnings)
        if leak_hits:
            warnings.append("导演翻译命中过现代词，已从生成约束中清理。")
        return translation.model_copy(
            update={
                "raw_intent": raw_intent.strip(),
                "internalized_actions": cleaned_actions,
                "scene_constraints": cleaned_constraints,
                "forbidden_leaks": list(
                    dict.fromkeys([*translation.forbidden_leaks, *cls._detected_modern_terms(raw_intent), *leak_hits])
                ),
                "style_register": translation.style_register or (work_skill.voice_rules[:3] if work_skill else []),
                "status": "generated",
                "warnings": warnings,
            }
        )

    @staticmethod
    def _detected_modern_terms(text: str) -> list[str]:
        return [word for word in MODERN_FORBIDDEN_WORDS if word in text]

    @staticmethod
    def _clean_modern_terms(text: str) -> str:
        cleaned = text
        replacements = {
            "心理压力": "心事沉重",
            "关系变化": "彼此言行有异",
            "信息反转": "旧事忽有新证",
            "情绪价值": "言语慰藉",
            "创伤": "旧痛",
            "压迫感": "逼人气势",
            "安全感": "安稳之感",
            "自我认同": "自知自处",
            "边界感": "礼数分寸",
            "原生家庭": "家中旧事",
            "精神崩塌": "心神大乱",
            "压迫机制": "层层逼迫",
            "家庭暴力": "家中欺凌",
            "权力结构": "尊卑势分",
            "核心伏笔": "旧线索",
            "主线推进": "正事往前走",
            "人物弧光": "人物转折",
        }
        for source, target in replacements.items():
            cleaned = cleaned.replace(source, target)
        return cleaned.strip()


class RevivalDiagnosisBuilder:
    def build(
        self,
        *,
        gate_result: CleanProseGateResult,
        retry_count: int,
    ) -> RevivalDiagnosis:
        failure_reasons = [f"{hit.label}（{hit.excerpt}）" for hit in gate_result.hits]
        status = "pass" if gate_result.passed else "fail"
        recommended_fix = ""
        if not gate_result.passed:
            recommended_fix = "对照标出的段落和篇幅要求修订，再检查正文。"
        return RevivalDiagnosis(
            status=status,
            gate_results=[gate_result],
            contamination_hits=gate_result.hits,
            retry_count=retry_count,
            failure_reasons=failure_reasons,
            recommended_fix=recommended_fix,
        )


class BlindChallengeBuilder:
    def build(
        self,
        chapter_text: str,
        target_chars: int = 1000,
        *,
        source_text: str | None = None,
        source_chapters: list[RevivalChapter] | None = None,
        canon_excerpt_count: int = 3,
    ) -> BlindChallenge:
        chapter_text = chapter_text.strip()
        heading = _CHAPTER_HEADING_RE.match(chapter_text)
        if heading:
            chapter_text = chapter_text[heading.end():].strip()
        excerpt, chinese_count = _take_chinese_chars(chapter_text, target_chars)
        generated = BlindChallengeExcerpt(
            excerpt_id="generated",
            text=excerpt,
            excerpt_char_count=chinese_count,
            source_note="generated",
        )
        canon_excerpts = self._canon_excerpts(
            target_chars=target_chars,
            source_text=source_text,
            source_chapters=source_chapters,
            canon_excerpt_count=canon_excerpt_count,
        )
        excerpts = [generated, *canon_excerpts]
        length = min(item.excerpt_char_count for item in excerpts)
        for item in excerpts:
            if item.excerpt_char_count > length:
                item.text, item.excerpt_char_count = _take_chinese_chars(item.text, length)
        secrets.SystemRandom().shuffle(excerpts)
        labeled_excerpts = [
            item.model_copy(update={"excerpt_id": chr(ord("A") + index)})
            for index, item in enumerate(excerpts)
        ]
        generated_excerpt_id = next(
            (item.excerpt_id for item in labeled_excerpts if item.source_note == "generated"),
            None,
        )
        return BlindChallenge(
            excerpt_text=generated.text,
            excerpt_char_count=generated.excerpt_char_count,
            source_label_hidden=True,
            excerpts=[
                item.model_copy(update={"source_note": ""}) for item in labeled_excerpts
            ],
            generated_excerpt_id=generated_excerpt_id,
        )

    def _canon_excerpts(
        self,
        *,
        target_chars: int,
        source_text: str | None,
        source_chapters: list[RevivalChapter] | None,
        canon_excerpt_count: int,
    ) -> list[BlindChallengeExcerpt]:
        sources: list[tuple[str, str]] = []
        if source_chapters and len(source_chapters) == 1 and source_chapters[0].title == "全文":
            source_chapters = ChapterSplitter().split(source_chapters[0].text)
        if source_chapters:
            for chapter in source_chapters:
                if _chinese_char_count(chapter.text) >= max(20, target_chars // 2):
                    note = (
                        f"chapter_{chapter.chapter_number}"
                        if chapter.chapter_number is not None
                        else "chapter"
                    )
                    sources.append((note, chapter.text))
        elif source_text:
            sources.append(("source", source_text))

        excerpts: list[BlindChallengeExcerpt] = []
        for index, (note, text) in enumerate(sources):
            if len(excerpts) >= canon_excerpt_count:
                break
            excerpt, count = _take_chinese_chars(text.strip(), target_chars)
            if count == 0:
                continue
            excerpts.append(
                BlindChallengeExcerpt(
                    excerpt_id=f"canon_{index + 1}",
                    text=excerpt,
                    excerpt_char_count=count,
                    source_note=note,
                )
            )

        if len(excerpts) < canon_excerpt_count and source_text:
            excerpts.extend(
                self._fallback_windows(
                    source_text,
                    target_chars=target_chars,
                    start_index=len(excerpts),
                    needed=canon_excerpt_count - len(excerpts),
                )
            )
        return excerpts[:canon_excerpt_count]

    def _fallback_windows(
        self,
        source_text: str,
        *,
        target_chars: int,
        start_index: int,
        needed: int,
    ) -> list[BlindChallengeExcerpt]:
        clean_text = source_text.strip()
        if not clean_text:
            return []
        windows: list[BlindChallengeExcerpt] = []
        starts = [
            0,
            max(0, len(clean_text) // 2),
            max(0, len(clean_text) - target_chars * 2),
        ]
        for offset in starts:
            if len(windows) >= needed:
                break
            excerpt, count = _take_chinese_chars(clean_text[offset:], target_chars)
            if count == 0:
                continue
            number = start_index + len(windows) + 1
            windows.append(
                BlindChallengeExcerpt(
                    excerpt_id=f"canon_{number}",
                    text=excerpt,
                    excerpt_char_count=count,
                    source_note=f"source_window_{number}",
                )
            )
        return windows


class BlindJudge:
    def __init__(
        self,
        settings: AppSettings,
        llm_service: LiteLLMService,
    ):
        self.settings = settings
        self.llm_service = llm_service

    async def judge(
        self,
        *,
        challenge: BlindChallenge,
        style_bible: RevivalStyleBible,
        round_number: int = 1,
    ) -> BlindJudgeRound:
        if not challenge.generated_excerpt_id or len(challenge.excerpts) < 2 or not challenge.excerpt_char_count:
            decision = BlindJudgeDecision(
                suspected_excerpt_id="",
                confidence=0.0,
                reason="盲测挑战缺少可判别片段。",
            )
            return BlindJudgeRound(
                round_number=round_number,
                generated_excerpt_id=challenge.generated_excerpt_id,
                decision=decision,
                passed=False,
                skipped=True,
            )

        prompt = render_prompt(
            "revival/blind_judge.txt",
            style_bible=style_bible.model_dump(mode="json"),
            excerpts=[
                {
                    "excerpt_id": item.excerpt_id,
                    "text": item.text,
                    "excerpt_char_count": item.excerpt_char_count,
                }
                for item in challenge.excerpts
            ],
        )
        decision = await self.llm_service.complete_structured(
            model=self.settings.models.quality_model,
            messages=[{"role": "user", "content": prompt}],
            response_model=BlindJudgeDecision,
            temperature=0.1,
            max_tokens=1200,
            operation="revival_blind_judge",
        )
        assert isinstance(decision, BlindJudgeDecision)
        return self.evaluate_decision(
            challenge=challenge,
            decision=decision,
            round_number=round_number,
            confidence_threshold=self.settings.tuning.blind_judge_confidence_threshold,
        )

    @staticmethod
    def evaluate_decision(
        *,
        challenge: BlindChallenge,
        decision: BlindJudgeDecision,
        round_number: int,
        confidence_threshold: float,
    ) -> BlindJudgeRound:
        generated_id = challenge.generated_excerpt_id
        if decision.suspected_excerpt_id not in {item.excerpt_id for item in challenge.excerpts}:
            return BlindJudgeRound(
                round_number=round_number,
                generated_excerpt_id=generated_id,
                decision=decision,
                passed=False,
                skipped=True,
                failure_reasons=["判别器返回了无效的片段编号。"],
            )
        caught_generated = (
            bool(generated_id)
            and decision.suspected_excerpt_id == generated_id
            and decision.confidence >= confidence_threshold
        )
        failure_reasons: list[str] = []
        if caught_generated:
            failure_reasons.append(
                f"盲测判别器以 {decision.confidence:.2f} 置信度识别出生成片段。"
            )
            if decision.reason:
                failure_reasons.append(decision.reason)
            failure_reasons.extend(decision.unlike_sentences[:3])
            failure_reasons.extend(decision.rewrite_guidance[:3])
        return BlindJudgeRound(
            round_number=round_number,
            generated_excerpt_id=generated_id,
            decision=decision,
            passed=not caught_generated,
            failure_reasons=failure_reasons,
        )

    @staticmethod
    def report(
        *,
        rounds: list[BlindJudgeRound],
        confidence_threshold: float,
    ) -> BlindJudgeReport:
        if not rounds or rounds[-1].skipped:
            return BlindJudgeReport(
                status="skipped",
                confidence_threshold=confidence_threshold,
                rounds=rounds,
            )
        return BlindJudgeReport(
            status="pass" if rounds[-1].passed else "fail",
            confidence_threshold=confidence_threshold,
            rounds=rounds,
        )


class TrustReportBuilder:
    def build(
        self,
        *,
        manifest: Any | None = None,
        diagnosis: RevivalDiagnosis | None = None,
        blind_judge_report: BlindJudgeReport | None = None,
        blind_challenge: BlindChallenge | None = None,
        chapter_number: int | None = None,
    ) -> RevivalTrustReport:
        manifest_check, latest_chapter = self._manifest_check(manifest)
        quality_check = self._quality_check(latest_chapter)
        diagnosis_check = self._diagnosis_check(diagnosis)
        blind_check = self._blind_judge_check(blind_judge_report, has_chapter=latest_chapter is not None)
        human_check = self._human_rating_check(blind_challenge)
        checks = [manifest_check, quality_check, diagnosis_check, blind_check, human_check]

        if latest_chapter is not None and chapter_number is None:
            chapter_number = getattr(latest_chapter, "chapter_number", None)

        status = self._overall_status(checks, has_chapter=latest_chapter is not None)
        recommended_actions = [
            check.recommended_action
            for check in checks
            if check.status in {"warning", "fail"} and check.recommended_action
        ]
        revision_notes = self._revision_notes(checks)
        return RevivalTrustReport(
            status=status,
            summary=self._summary_for_status(status),
            checks=checks,
            recommended_actions=list(dict.fromkeys(recommended_actions)),
            revision_notes=revision_notes,
            generated_at=datetime.now(timezone.utc),
            chapter_number=chapter_number,
        )

    @staticmethod
    def _latest_chapter(manifest: Any | None) -> Any | None:
        chapters = getattr(manifest, "chapters", None) or []
        return chapters[-1] if chapters else None

    def _manifest_check(self, manifest: Any | None) -> tuple[RevivalTrustCheck, Any | None]:
        latest = self._latest_chapter(manifest)
        if manifest is None or latest is None:
            run_status = getattr(manifest, "status", "") if manifest is not None else ""
            status = "fail" if run_status == "failed" else "not_ready"
            return (
                RevivalTrustCheck(
                    id="run_manifest",
                    label="运行清单",
                    status=status,
                    expected="生成本章并保存正文。",
                    observed="运行失败，尚未发现章节运行记录。" if status == "fail" else "尚未发现章节运行记录。",
                    source="run_manifest",
                    recommended_action="查看运行错误并重新生成。" if status == "fail" else "先选择人物走向并生成章节。",
                ),
                latest,
            )
        run_status = getattr(manifest, "status", "")
        chapter_status = getattr(latest, "status", "")
        if run_status == "failed" or str(chapter_status).startswith("failed"):
            status = "fail"
            action = "查看未通过的检查，根据具体评语修改候选稿。"
        elif run_status == "completed_with_warnings" or chapter_status == "completed_with_warnings":
            status = "warning"
            action = "对照评语检查本章，再决定是否修订。"
        else:
            status = "pass"
            action = ""
        return (
            RevivalTrustCheck(
                id="run_manifest",
                label="运行清单",
                status=status,
                evidence=[f"run_status={run_status}", f"chapter_status={chapter_status}"],
                expected="本章已生成并通过检查。",
                observed={
                    "pass": "已生成正文。",
                    "warning": "正文已生成，有待复核的项目。",
                    "fail": "本轮未生成通过检查的正文。",
                }[status],
                source="run_manifest",
                recommended_action=action,
            ),
            latest,
        )

    @staticmethod
    def _quality_check(latest_chapter: Any | None) -> RevivalTrustCheck:
        report = getattr(latest_chapter, "quality_report", None) if latest_chapter is not None else None
        if report is None:
            return RevivalTrustCheck(
                id="quality_report",
                label="章节质量",
                status="not_ready",
                expected="生成章节后可查看质量评语。",
                observed="尚无章节质量报告。",
                source="quality_report",
                recommended_action="先完成章节生成。",
            )
        verdict = getattr(report, "verdict", "")
        score = getattr(report, "score", None)
        issues = list(getattr(report, "issues", None) or [])
        reason = getattr(report, "reason", "")
        evidence = issues[:5]
        if reason and reason not in evidence:
            evidence.append(reason)
        if score is None:
            status = "warning"
            observed = "模型未评分，仅完成规则检查。"
            action = "检查模型连接后重新评审。"
        else:
            status = "pass" if verdict == "pass" and not issues else "warning"
            observed = f"质量分 {score:.3f}。" + ("达到评分要求，请结合评语复核。" if status == "pass" else "请按评语修订。")
            action = "" if status == "pass" else "按评语修订章节后重新评审。"
        return RevivalTrustCheck(
            id="quality_report",
            label="章节质量",
            status=status,
            evidence=evidence,
            expected="章节达到质量阈值，且没有待修订的问题。",
            observed=observed,
            source="quality_report",
            recommended_action=action,
        )

    @staticmethod
    def _diagnosis_check(diagnosis: RevivalDiagnosis | None) -> RevivalTrustCheck:
        if diagnosis is None:
            return RevivalTrustCheck(
                id="revival_diagnosis",
                label="作者声口与正文检查",
                status="not_ready",
                expected="完成篇幅、文风与正文检查。",
                observed="尚无正文检查结果。",
                source="revival_diagnosis",
                recommended_action="先完成章节生成。",
            )
        if diagnosis.status == "fail":
            status = "fail"
            action = diagnosis.recommended_fix or "重新生成正文，并清除说明性/现代化污染词。"
        elif diagnosis.status == "warning" or diagnosis.contamination_hits:
            status = "warning"
            action = diagnosis.recommended_fix or "按命中的污染词和声口漂移证据修订。"
        else:
            status = "pass"
            action = ""
        evidence = [f"status={diagnosis.status}", f"retry_count={diagnosis.retry_count}"]
        evidence.extend(diagnosis.failure_reasons[:5] or [hit.label for hit in diagnosis.contamination_hits[:5]])
        return RevivalTrustCheck(
            id="revival_diagnosis",
            label="作者声口与正文检查",
            status=status,
            evidence=evidence,
            expected="正文与原作风格相符，篇幅足够，无额外说明。",
            observed=f"正文检查发现 {len(diagnosis.contamination_hits)} 项问题。",
            source="revival_diagnosis",
            recommended_action=action,
        )

    @staticmethod
    def _blind_judge_check(
        blind_judge_report: BlindJudgeReport | None,
        *,
        has_chapter: bool,
    ) -> RevivalTrustCheck:
        if blind_judge_report is None:
            return RevivalTrustCheck(
                id="blind_judge",
                label="盲测判别",
                status="warning" if has_chapter else "not_ready",
                expected="盲测判别器未高置信识别生成段。",
                observed="本轮尚无盲测结果。",
                source="blind_judge_report",
                recommended_action="完成正文检查后再进行盲测。",
            )
        if blind_judge_report.status == "fail":
            status = "fail"
            action = "按盲测失败原因重写生成段，再重新盲测。"
        elif blind_judge_report.status == "skipped":
            status = "warning"
            action = "补齐盲测输入后重新生成报告。"
        else:
            status = "pass"
            action = ""
        latest = blind_judge_report.rounds[-1] if blind_judge_report.rounds else None
        evidence = [f"status={blind_judge_report.status}"]
        if latest is not None:
            if latest.skipped:
                if not latest.failure_reasons:
                    evidence.append(latest.decision.reason)
            else:
                evidence.append(f"confidence={latest.decision.confidence:.2f}")
            if blind_judge_report.status == "fail" and latest.decision.rewrite_guidance:
                evidence.append(latest.decision.reason)
                evidence.extend(latest.decision.rewrite_guidance[:3])
            else:
                evidence.extend(latest.failure_reasons[:5])
        return RevivalTrustCheck(
            id="blind_judge",
            label="盲测判别",
            status=status,
            evidence=evidence,
            expected="最终轮盲测未以高置信度抓出生成段。",
            observed={
                "pass": "判别器未能高置信度地识别续写。",
                "fail": "判别器识别出了续写片段。",
                "skipped": "本轮缺少有效的盲测结果。",
            }[blind_judge_report.status],
            source="blind_judge_report",
            recommended_action=action,
        )

    @staticmethod
    def _human_rating_check(blind_challenge: BlindChallenge | None) -> RevivalTrustCheck:
        ratings = blind_challenge.ratings if blind_challenge else None
        if ratings is None:
            return RevivalTrustCheck(
                id="human_blind_rating",
                label="人工盲测评分",
                status="not_ready",
                expected="人工评分若存在，应不低于 3 分。",
                observed="尚未进行人工评分。",
                source="blind_challenge",
            )
        scores = [
            score
            for score in [
                ratings.voice_match_score,
                ratings.rhythm_match_score,
                ratings.character_voice_score,
            ]
            if score is not None
        ]
        if not scores:
            return RevivalTrustCheck(
                id="human_blind_rating",
                label="人工盲测评分",
                status="warning",
                evidence=["scores=[]", ratings.notes] if ratings.notes else ["scores=[]"],
                expected="声口、节奏、人物评分至少填写一项，且已填写评分不低于 3 分。",
                observed="人工评分已提交，但没有可用分数。",
                source="blind_challenge",
                recommended_action="补填声口、节奏或人物评分后重新保存盲测评分。",
            )
        low_scores = [score for score in scores if score < 3]
        status = "warning" if low_scores else "pass"
        return RevivalTrustCheck(
            id="human_blind_rating",
            label="人工盲测评分",
            status=status,
            evidence=[f"scores={scores}", ratings.notes] if ratings.notes else [f"scores={scores}"],
            expected="声口、节奏、人物评分均不低于 3 分。",
            observed="存在低分项。" if low_scores else "人工评分未发现低分项。",
            source="blind_challenge",
            recommended_action="按人工备注修订声口、节奏或人物对白。" if low_scores else "",
        )

    @staticmethod
    def _overall_status(
        checks: list[RevivalTrustCheck],
        *,
        has_chapter: bool,
    ) -> str:
        if any(check.status == "fail" for check in checks):
            return "fail"
        if not has_chapter:
            return "not_ready"
        if any(
            check.status == "warning"
            or (check.status == "not_ready" and check.id != "human_blind_rating")
            for check in checks
        ):
            return "warning"
        return "pass"

    @staticmethod
    def _revision_notes(checks: list[RevivalTrustCheck]) -> list[str]:
        notes: list[str] = []
        priority = {"fail": 0, "warning": 1}
        risky_checks = sorted(
            [check for check in checks if check.status in priority and check.id != "run_manifest"],
            key=lambda check: (priority[check.status], check.id),
        )
        if not risky_checks:
            return notes
        for check in risky_checks:
            metadata = ("status=", "confidence=", "retry_count=", "scores=")
            evidence = "；".join(item for item in check.evidence if item and not item.startswith(metadata))
            parts = [f"{check.label}：{check.recommended_action or check.observed or '按该项证据修订。'}"]
            if evidence:
                parts.append(f"证据：{evidence}")
            notes.append("".join(parts))
        return list(dict.fromkeys(notes))

    @staticmethod
    def _summary_for_status(status: str) -> str:
        return {
            "pass": "自动检查已通过。请连读上文和新章，确认是否采用。",
            "warning": "章节已生成，但存在需要修订或补验的可信风险。",
            "fail": "本章尚未通过检查，请先处理下方问题。",
            "not_ready": "已完成分析或尚未生成章节，可信评审还不能判定。",
        }.get(status, "可信状态未知。")
