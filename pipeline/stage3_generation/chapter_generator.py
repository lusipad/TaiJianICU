from __future__ import annotations

import json
import re

from config.settings import AppSettings, render_prompt
from core.models.chapter_brief import ChapterBrief
from core.models.lorebook import LorebookBundle
from core.llm.litellm_client import LiteLLMService
from core.models.skeleton import ChapterSkeleton
from core.models.style_profile import StyleProfile
from core.models.world_model import WorldModel
from pipeline.revival import ChapterSplitter, StyleBibleBuilder, _chinese_char_count


class ChapterGenerator:
    _SIMPLIFIED_TO_TRADITIONAL = str.maketrans(
        {
            "这": "這",
            "为": "為",
            "来": "來",
            "个": "個",
            "门": "門",
            "们": "們",
            "说": "說",
            "时": "時",
            "过": "過",
            "后": "後",
            "话": "話",
        }
    )
    _TRADITIONAL_TO_SIMPLIFIED = str.maketrans(
        {
            "這": "这",
            "為": "为",
            "來": "来",
            "個": "个",
            "門": "门",
            "們": "们",
            "說": "说",
            "時": "时",
            "過": "过",
            "後": "后",
            "話": "话",
        }
    )

    def __init__(self, settings: AppSettings, llm_service: LiteLLMService):
        self.settings = settings
        self.llm_service = llm_service

    @staticmethod
    def _voice_guide(samples: list[str] | None, draft: str = "") -> str:
        source = "\n\n".join(samples or [])
        builder = StyleBibleBuilder()
        reference = builder.measure(source)
        if reference.chinese_char_count < 200:
            return "原稿节选有限，按已有原文的叙述习惯写作。"
        lines = ["原稿节奏：" + reference.rhythm_summary() + "。"]
        if len(samples) == 1:
            chapters = ChapterSplitter().split(source)
            if len(chapters) > 1:
                lengths = [_chinese_char_count(chapter.text) for chapter in chapters]
                lines.append(f"参考章节正文为 {min(lengths)} 至 {max(lengths)} 个汉字。按原章的事件密度推进，优先满足本章明确的篇幅要求。")
        if draft:
            current = builder.measure(draft)
            lines.append(f"本稿 {current.chinese_char_count} 个汉字，{current.rhythm_summary()}。")
        lines.append("统计只供比较，随场景变化。原文中一段容纳了哪些动作、话语、判断？独句落在什么转折上？沿用这种组织方式。")
        paragraphs = [p.strip() for p in source.splitlines() if 18 <= _chinese_char_count(p) <= 95]
        for label, pattern in (
            ("叙述者怎样写人物心念", r"心里|心中|心头|暗想|心想|只觉|最在意|心下"),
            ("怎样设喻", r"像是|如同|仿佛|好似|犹如|一样"),
            ("对白和叙述如何穿插", r"[”」』].{2,30}[“「『]"),
        ):
            example = next((p for p in paragraphs if re.search(pattern, p)), None)
            if example:
                lines.append(f"{label}：{example}")
                paragraphs.remove(example)
        return "\n".join(lines)

    @staticmethod
    def _world_context_text(world_model: WorldModel | None) -> str:
        if world_model is None:
            return "无"
        lines: list[str] = []
        if world_model.summary:
            lines.append(f"摘要：{world_model.summary}")
        if world_model.world_tensions:
            lines.append(f"世界张力：{'；'.join(world_model.world_tensions[:3])}")
        if world_model.canon_facts:
            lines.append(
                "不可违背设定："
                + "；".join(fact.statement for fact in world_model.canon_facts[:3])
            )
        return "\n".join(lines) if lines else "无"

    @staticmethod
    def _lorebook_context_text(lorebook_context: LorebookBundle | None) -> str:
        if lorebook_context is None or not lorebook_context.hits:
            return "无"
        hit_ids = {item.entry_id for item in lorebook_context.hits}
        matched_entries = [
            entry for entry in lorebook_context.entries if entry.entry_id in hit_ids
        ]
        if not matched_entries:
            return "无"
        return "\n".join(
            f"- {entry.title}: {entry.content}" for entry in matched_entries
        )

    @staticmethod
    def strip_output_shell(text: str) -> str:
        cleaned = text.strip()
        cleaned = re.sub(r"^```(?:\w+)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = re.sub(
            r"^以下(?:为|是).{0,20}(?:正文|续写|草稿|润色稿|修订稿)[：:]\s*",
            "",
            cleaned,
        )
        cleaned = re.sub(r"^(?:-{3,}|={3,})\s*", "", cleaned)
        return ChapterGenerator.normalize_guardrail_script_markers(cleaned.strip())

    @classmethod
    def normalize_guardrail_script_markers(cls, text: str) -> str:
        simplified_count = sum(text.count(char) for char in "这为来个门们说时过后话")
        traditional_count = sum(text.count(char) for char in "這為來個門們說時過後話")
        if simplified_count == 0 or traditional_count == 0:
            return text
        if simplified_count > traditional_count:
            return text.translate(cls._TRADITIONAL_TO_SIMPLIFIED)
        if traditional_count > simplified_count:
            return text.translate(cls._SIMPLIFIED_TO_TRADITIONAL)
        return text

    @staticmethod
    def sanitize_generation_payload(value):
        if isinstance(value, dict):
            return {
                key: ChapterGenerator.sanitize_generation_payload(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [ChapterGenerator.sanitize_generation_payload(item) for item in value]
        if not isinstance(value, str):
            return value
        cleaned = value
        replacements = {
            "宿命之问": "疑问",
            "宿命": "命数",
            "象征意义": "影子里的话头",
            "象征": "影子",
            "主题升华": "场面收束",
            "主题": "话头",
            "结构性风险": "场面旁逸",
            "结构风险": "场面旁逸",
            "现实苦难": "眼前苦楚",
            "活生生的注脚": "眼前一事",
            "无声在场": "远远看见",
        }
        for source, target in replacements.items():
            cleaned = cleaned.replace(source, target)
        return cleaned

    async def generate(
        self,
        *,
        skeleton: ChapterSkeleton,
        style_profile: StyleProfile,
        style_samples: list[str],
        world_model: WorldModel | None = None,
        chapter_brief: ChapterBrief | None = None,
        lorebook_context: LorebookBundle | None = None,
    ) -> str:
        prompt = render_prompt(
            "generation/chapter_draft.txt",
            voice_guide=self._voice_guide(style_samples),
            style_profile=style_profile.model_dump(mode="json"),
            style_samples=style_samples,
            chapter_skeleton=self.sanitize_generation_payload(
                skeleton.model_dump(mode="json")
            ),
            world_model=self._world_context_text(world_model),
            chapter_brief=(
                self.sanitize_generation_payload(chapter_brief.model_dump(mode="json"))
                if chapter_brief
                else {}
            ),
            lorebook_context=self._lorebook_context_text(lorebook_context),
        )
        draft = await self.llm_service.complete_text(
            model=self.settings.models.draft_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=self.settings.models.chapter_max_tokens,
            operation="stage3_generate_draft",
        )
        return self.strip_output_shell(draft.text)

    async def polish(
        self,
        *,
        draft_text: str,
        style_profile: StyleProfile,
        style_samples: list[str] | None = None,
        world_model: WorldModel | None = None,
        chapter_brief: ChapterBrief | None = None,
        lorebook_context: LorebookBundle | None = None,
    ) -> str:
        prompt = render_prompt(
            "generation/style_polish.txt",
            voice_guide=self._voice_guide(style_samples, draft_text),
            style_profile=style_profile.model_dump(mode="json"),
            style_samples=style_samples or [],
            world_model=self._world_context_text(world_model),
            chapter_brief=(
                self.sanitize_generation_payload(chapter_brief.model_dump(mode="json"))
                if chapter_brief
                else {}
            ),
            lorebook_context=self._lorebook_context_text(lorebook_context),
            draft_text=draft_text,
        )
        polished = await self.llm_service.complete_text(
            model=self.settings.models.draft_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=self.settings.models.chapter_max_tokens,
            operation="stage3_polish_draft",
        )
        return self.strip_output_shell(polished.text)

    async def revise(
        self,
        *,
        draft_text: str,
        style_profile: StyleProfile,
        issues: list[str],
        skeleton: ChapterSkeleton,
        style_samples: list[str] | None = None,
        world_model: WorldModel | None = None,
        chapter_brief: ChapterBrief | None = None,
        lorebook_context: LorebookBundle | None = None,
    ) -> str:
        issue_guidance = self._revision_issue_guidance(issues)
        prompt = (
            "在待修订正文上逐条落实修改意见。局部修订保留无关段落。若指出全章声口、节奏或叙述方式偏离，"
            "可重排段落、合并对白、重写场面，只保留约定的事件和因果。"
            "依原文决定叙述者何时直接点明心理，何时通过行动揭示，勿把所有段落改成逐句问答。"
            "核对原稿末段中人物的位置、物件归属和已经发生的动作，避免重新演一遍。"
            "只返回完整修订正文。\n\n"
            f"[问题]\n{json.dumps(issues, ensure_ascii=False, indent=2)}\n\n"
            f"[修订动作]\n{issue_guidance}\n\n"
            f"[风格画像]\n{style_profile.model_dump_json(indent=2)}\n\n"
            f"[原作行文与本稿差异]\n{self._voice_guide(style_samples, draft_text)}\n\n"
            f"[参考原著片段，首段为原稿末尾]\n{json.dumps(style_samples or [], ensure_ascii=False, indent=2)}\n\n"
            f"[世界约束]\n{self._world_context_text(world_model)}\n\n"
            "[章节 brief]\n"
            f"{json.dumps(self.sanitize_generation_payload(chapter_brief.model_dump(mode='json')), ensure_ascii=False, indent=2) if chapter_brief else '无'}\n\n"
            f"[Lorebook 命中]\n{self._lorebook_context_text(lorebook_context)}\n\n"
            "[章节骨架]\n"
            f"{json.dumps(self.sanitize_generation_payload(skeleton.model_dump(mode='json')), ensure_ascii=False, indent=2)}\n\n"
            f"[待修订正文]\n{draft_text}"
        )
        revised = await self.llm_service.complete_text(
            model=self.settings.models.draft_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=self.settings.models.chapter_max_tokens,
            operation="stage3_revise_draft",
        )
        return self.strip_output_shell(revised.text)

    @staticmethod
    def _revision_issue_guidance(issues: list[str]) -> str:
        guidance = [
            "- 只输出修订后的正文，不要解释你做了什么。",
            "- 修订必须落在场面、对白、动作、旧物、景物和转场上，不要写成提纲或评论。",
        ]
        joined = "\n".join(issues)
        if "低于源文本章节长度基线" in joined or "正文过短" in joined:
            match = re.search(r"(?:低于源文本章节长度基线|正文过短)[：:]\s*(\d+)\s*/\s*(\d+)", joined)
            target = f"至少 {match.group(2)} 个中文字符" if match else "达到原作章节常规篇幅"
            guidance.append(
                f"- 正文篇幅不足：必须补足到{target}，低于该长度仍视为失败；"
                "不要只替换词句，也不要靠开篇回顾凑字；应补足当前场面的"
                "人物进退、具体动作、对话回合和场景转换。"
            )
        if "近章开头重复" in joined:
            guidance.append(
                "- 近章开头重复：必须重写当前正文开头前两段，换入场人物、地点、物件或转场焦点；"
                "不得保留待修订正文开头的起句、句序、同一串事件回顾。"
            )
        if "对白比例偏离原文" in joined:
            match = re.search(r"对白比例偏离原文：\s*([0-9.]+)\s*/\s*([0-9.]+)", joined)
            if match:
                current = float(match.group(1))
                expected = float(match.group(2))
                if current > expected:
                    guidance.append(
                        "- 对白比例高于原文：删减连续对白和直白问答，改为叙事、动作、神色、旁人传话、"
                        "器物细节和场面调度穿插推进。"
                    )
                else:
                    guidance.append(
                        "- 对白比例低于原文：补足人物之间的短句往来、称谓试探和含蓄应答，"
                        "不要只用旁白概括人物心事。"
                    )
            else:
                guidance.append(
                    "- 对白比例偏离原文：按原作声口重新平衡对白与叙事，避免连续长段旁白或连续直白问答。"
                )
        if "繁简混杂" in joined:
            guidance.append(
                "- 统一字形：按待修订正文中的主导字形通篇统一，不要只在“话说/原来”等套语里混入另一套字形。"
            )
        if "解释性抒情腔" in joined:
            guidance.append(
                "- 删除“像是、命运、象征、主题、结构”等解释句，改成可见的动作、称谓、物件和景物。"
            )
        return "\n".join(guidance)
