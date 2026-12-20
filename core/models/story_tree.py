from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _StrictTreeModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CharacterVisualAnchor(_StrictTreeModel):
    name: str
    appearance: str = ""
    costume: str = ""
    color_accent: str = ""
    portrait_prompt: str = ""
    portrait_filename: str | None = None
    portrait_url: str | None = None


class VisualBible(_StrictTreeModel):
    art_style: str = "东方暗调电影写实插画，细雨夜色与暖铜灯火质感，高对比光影，无文字水印"
    palette: str = "玄青、湿石板灰、暗铜金与微弱烛火暖橙"
    lighting: str = "低照度侧逆光、雨雾体积光、局部暖色灯影"
    camera_language: str = "16:9 电影宽画幅，中近景与纵深构图，保留叙事留白"
    negative_prompt: str = "文字, 水印, 现代西装, 低清畸变, 廉价塑料感, 多余肢体"
    character_anchors: list[CharacterVisualAnchor] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StoryNodeMedia(_StrictTreeModel):
    image_filename: str | None = None
    image_url: str | None = None
    vertical_image_url: str | None = None
    music_url: str | None = None
    image_prompt: str = ""
    image_provider: str | None = None
    image_is_placeholder: bool = False
    image_status: Literal["idle", "generating", "ready", "failed"] = "idle"
    image_error: str | None = None
    video_filename: str | None = None
    video_url: str | None = None
    video_prompt: str = ""
    video_provider: str | None = None
    video_status: Literal["idle", "generating", "ready", "failed"] = "idle"
    video_error: str | None = None
    has_audio: bool = False
    source_mode: Literal["api", "manual_upload", "builtin_asset", "placeholder"] = "api"
    updated_at: datetime | None = None


class StoryVisualBeat(_StrictTreeModel):
    beat_id: str
    label: str
    start_paragraph: int = Field(default=0, ge=0)
    end_paragraph: int = Field(default=0, ge=0)
    focus_characters: list[str] = Field(default_factory=list)
    camera_note: str = ""
    audio_note: str = ""
    media: StoryNodeMedia = Field(default_factory=StoryNodeMedia)


class StoryRelationshipState(_StrictTreeModel):
    character_name: str
    role_tag: str = ""
    trust: int = Field(default=0, ge=-5, le=5)
    tension: int = Field(default=3, ge=0, le=10)
    mood: str = "克制"
    note: str = ""


class StoryClueItem(_StrictTreeModel):
    clue_id: str
    name: str
    category: Literal["物证", "暗号", "隐秘", "人物"] = "物证"
    summary: str = ""
    acquired_at_node: str = "root"
    is_key: bool = False


class StoryEndingInfo(_StrictTreeModel):
    ending_code: str
    title: str
    image_url: str | None = None
    tier: Literal["true", "good", "normal", "bad"] = "normal"
    epilogue: str = ""
    unlock_summary: str = ""


class StoryEndingVariant(StoryEndingInfo):
    tier: Literal["true", "good", "normal", "bad"] = "good"
    required_flags: list[str] = Field(default_factory=list)
    any_flags: list[str] = Field(default_factory=list)
    min_flags: int = 0
    counted_flags: list[str] = Field(default_factory=list)

    def matches(self, flags: set[str]) -> bool:
        count = len(flags.intersection(self.counted_flags)) if self.counted_flags else len(flags)
        return (
            flags.issuperset(self.required_flags)
            and (not self.any_flags or not flags.isdisjoint(self.any_flags))
            and count >= self.min_flags
        )


class StoryFateFlagDef(_StrictTreeModel):
    flag_id: str
    label: str
    summary: str = ""
    source_node_id: str = ""
    source_chapter: int = 0


class StoryButterflyEcho(_StrictTreeModel):
    flag_id: str
    title: str
    note: str
    passage: str = ""


class StoryChoiceOption(_StrictTreeModel):
    id: str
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
    preview_image_filename: str | None = None
    preview_image_url: str | None = None
    required_clue_ids: list[str] = Field(default_factory=list)
    stat_effects: list[str] = Field(default_factory=list)
    grants_flags: list[str] = Field(default_factory=list)
    clears_flags: list[str] = Field(default_factory=list)
    is_secret: bool = False
    is_custom_action: bool = False
    child_node_ids: list[str] = Field(default_factory=list)


class StoryEdition(_StrictTreeModel):
    """A reading of the same chapter under an earlier set of decisions."""

    required_flags: list[str]
    title: str
    text: str
    summary: str
    branch_label: str
    choice_title: str = ""
    beats: list[StoryVisualBeat] = Field(min_length=1)
    portrait_overrides: dict[str, str] = Field(default_factory=dict)
    relationships: list[StoryRelationshipState] = Field(default_factory=list)
    ending: StoryEndingInfo | None = None

    @property
    def media(self) -> StoryNodeMedia:
        return self.beats[0].media


class StoryBranchNode(_StrictTreeModel):
    node_id: str
    parent_id: str | None = None
    chapter_number: int = Field(ge=0)
    title: str
    chapter_subtitle: str = ""
    branch_label: str = ""
    choice_id: str | None = None
    choice_title: str = ""
    variant_index: int = Field(default=1, ge=1)
    text: str = ""
    summary: str = ""
    ambience_preset: Literal["rain_night", "teahouse_ember", "river_fog", "dawn_tension", "silent"] = "rain_night"
    status: Literal[
        "root",
        "generating",
        "completed",
        "completed_with_warnings",
        "failed",
    ] = "completed"
    trust_status: Literal["pass", "warning", "fail", "not_ready"] | None = None
    quality_summary: str = ""
    blind_summary: str = ""
    error_message: str | None = None
    source_run_id: str | None = None
    relationships: list[StoryRelationshipState] = Field(default_factory=list)
    portrait_overrides: dict[str, str] = Field(default_factory=dict)
    clues: list[StoryClueItem] = Field(default_factory=list)
    consequence_notices: list[str] = Field(default_factory=list)
    grants_flags: list[str] = Field(default_factory=list)
    butterfly_echoes: list[StoryButterflyEcho] = Field(default_factory=list)
    converges_to_node_id: str | None = None
    ending: StoryEndingInfo | None = None
    ending_variants: list[StoryEndingVariant] = Field(default_factory=list)
    editions: list[StoryEdition] = Field(default_factory=list)
    choices: list[StoryChoiceOption] = Field(default_factory=list)
    beats: list[StoryVisualBeat] = Field(default_factory=list)
    media: StoryNodeMedia = Field(default_factory=StoryNodeMedia)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def edit_target(self, edition_flags: list[str] | None) -> StoryBranchNode | StoryEdition:
        if not edition_flags:
            return self
        for version in self.editions:
            if version.required_flags == edition_flags:
                return version
        raise ValueError("找不到所选世界线的正文")

    def for_flags(self, flags: set[str]) -> StoryBranchNode:
        """Prefer the most specific edition and leave the shared manuscript intact."""
        version = next((v for v in self.editions if flags.issuperset(v.required_flags)), None)
        node = self
        if version:
            node = self.model_copy(update={
                "title": version.title,
                "chapter_subtitle": version.title.partition(" · ")[2] or version.title,
                "text": version.text,
                "summary": version.summary,
                "branch_label": version.branch_label,
                "choice_title": version.choice_title or self.choice_title,
                "beats": version.beats,
                "media": version.beats[0].media.model_copy(update={"music_url": self.media.music_url}),
                "portrait_overrides": version.portrait_overrides,
                "relationships": version.relationships,
                "ending": version.ending or self.ending,
            })
        ending = next((v for v in self.ending_variants if v.matches(flags)), None)
        if ending:
            node = node.model_copy(update={"ending": ending})
        passages = [e.passage for e in self.butterfly_echoes if e.passage and e.flag_id in flags]
        if not passages:
            return node
        paragraphs = [line.strip() for line in node.text.splitlines() if line.strip()]
        paragraphs[1:1] = passages
        shift = len(passages)
        beats = [beat.model_copy(update={
            "start_paragraph": beat.start_paragraph + shift if beat.start_paragraph else 0,
            "end_paragraph": beat.end_paragraph + shift if beat.end_paragraph else 0,
        }) for beat in node.beats]
        return node.model_copy(update={"text": "\n\n".join(paragraphs), "beats": beats})


_CHAPTER_HEADING_PREFIX_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?第[一二三四五六七八九十百千万〇零两\d]+[章节回]"
)


def _format_chapter_block(node: StoryBranchNode) -> str:
    body = node.text.strip()
    if not body:
        return ""
    if node.parent_id is None:
        return body
    if node.converges_to_node_id and body.startswith("因果插幕 "):
        return f"第{node.chapter_number}回插幕　{body.removeprefix('因果插幕 ')}"
    if _CHAPTER_HEADING_PREFIX_RE.match(body):
        return body
    heading = f"第{node.chapter_number}章 {node.title}".strip()
    return f"{heading}\n\n{body}"


class StoryTree(_StrictTreeModel):
    schema_version: str = "1.0"
    tree_id: str
    work_title: str
    source_filename: str = ""
    root_node_id: str
    active_node_id: str
    visual_bible: VisualBible = Field(default_factory=VisualBible)
    fate_flags: list[StoryFateFlagDef] = Field(default_factory=list)
    nodes: dict[str, StoryBranchNode] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def active_path(self) -> list[StoryBranchNode]:
        return self.path_to(self.active_node_id)

    def path_to(self, node_id: str, *, flags: set[str] | None = None) -> list[StoryBranchNode]:
        path: list[StoryBranchNode] = []
        visited: set[str] = set()
        cursor = node_id
        while cursor and cursor not in visited:
            node = self.nodes.get(cursor)
            if node is None:
                break
            visited.add(cursor)
            path.append(node)
            cursor = node.parent_id or ""
        path.reverse()
        if flags:
            detours = {
                node.converges_to_node_id: node
                for node in self.nodes.values()
                if node.converges_to_node_id and flags.intersection(node.grants_flags)
            }
            return [
                step.for_flags(flags)
                for node in path
                for step in (detours.get(node.node_id), node)
                if step
            ]
        return path

    def children_of(self, node_id: str) -> list[StoryBranchNode]:
        children = [node for node in self.nodes.values() if node.parent_id == node_id]
        children.sort(key=lambda item: (item.created_at, item.node_id))
        return children

    def siblings_of(self, node_id: str) -> list[StoryBranchNode]:
        current = self.nodes.get(node_id)
        if current is None or current.parent_id is None:
            return []
        return self.children_of(current.parent_id)

    def export_path_text(self, node_id: str | None = None, *, flags: set[str] | None = None) -> str:
        target = node_id or self.active_node_id
        blocks = [
            block
            for node in self.path_to(target, flags=flags)
            if (block := _format_chapter_block(node))
        ]
        return "\n\n".join(blocks).strip()

    def compile_manuscript(
        self, node_id: str | None = None, *, fmt: str = "txt", flags: set[str] | None = None
    ) -> str:
        """Compile the chosen canon path into a clean publishable manuscript (txt or md)."""
        target = node_id or self.active_node_id
        path = self.path_to(target, flags=flags)
        blocks = [
            (node, block)
            for node in path
            if (block := _format_chapter_block(node))
        ]
        if not blocks:
            return ""
        last = path[-1]
        if self.fate_flags and last.ending and last.ending.epilogue:
            blocks.append((last, f"尾声　{last.ending.title}\n\n{last.ending.epilogue}"))
        if fmt == "md":
            parts = [f"# 《{self.work_title}》"]
            for idx, (node, block) in enumerate(blocks):
                lines = [ln.rstrip() for ln in block.splitlines()]
                first_line = lines[0].strip() if lines else ""
                body_lines = lines[1:] if len(lines) > 1 else []
                if first_line.startswith("#"):
                    heading = first_line
                elif idx == 0 and node.parent_id is None and first_line:
                    heading = f"## {first_line}"
                elif first_line:
                    heading = f"## {first_line}"
                else:
                    heading = f"## 第{node.chapter_number}章 {node.title}"
                body = "\n".join(body_lines).strip()
                parts.append(f"{heading}\n\n{body}" if body else heading)
            return "\n\n---\n\n".join(parts).strip() + "\n"
        return "\n\n".join(block for _, block in blocks).strip() + "\n"

    def export_active_path_text(self) -> str:
        return self.export_path_text(self.active_node_id)

    def exploration_stats(self) -> dict[str, int]:
        nodes = list(self.nodes.values())
        completed_nodes = sum(1 for item in nodes if item.status in {"root", "completed", "completed_with_warnings"})
        # Open-ended writing prompts have no expected destination until someone uses them.
        total_choices = sum(
            1 for item in nodes for choice in item.choices
            if choice.child_node_ids or not choice.is_custom_action
        )
        explored_choices = sum(
            1 for item in nodes for choice in item.choices if choice.child_node_ids
        )
        ending_codes: set[str] = set()
        for item in nodes:
            if item.ending is not None:
                ending_codes.add(item.ending.ending_code or item.node_id)
            for variant in item.ending_variants:
                ending_codes.add(variant.ending_code)
        active = self.nodes.get(self.active_node_id)
        clue_count = len(active.clues) if active else 0
        total_clues = len(
            {clue.clue_id for item in nodes for clue in item.clues}
        )
        denominator = max(1, total_choices)
        return {
            "node_count": len(nodes),
            "completed_nodes": completed_nodes,
            "explored_choices": explored_choices,
            "total_choices": total_choices,
            "exploration_percent": min(100, round(explored_choices / denominator * 100)) if total_choices else 100,
            "unlocked_endings": len(ending_codes),
            "active_clues": clue_count,
            "total_clues": total_clues,
        }
