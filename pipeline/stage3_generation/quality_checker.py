from __future__ import annotations

import asyncio
import json
from typing import Any

from deepeval.metrics import GEval
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from pydantic import BaseModel, Field

from config.settings import AppSettings
from core.llm.litellm_client import LiteLLMService
from core.models.skeleton import ChapterSkeleton
from pipeline.revival import _chinese_char_count


class QualityReport(BaseModel):
    score: float | None
    verdict: str
    reason: str = ""
    issues: list[str] = Field(default_factory=list)
    used_deepeval: bool = False


class LiteLLMDeepEvalModel(DeepEvalBaseLLM):
    def __init__(self, llm_service: LiteLLMService, model: str):
        self.llm_service = llm_service
        self._model = model
        super().__init__(model=model)

    def load_model(self, *args, **kwargs) -> "LiteLLMDeepEvalModel":
        return self

    def generate(self, prompt: str, **kwargs: Any) -> str:
        return asyncio.run(self.a_generate(prompt, **kwargs))

    async def a_generate(self, prompt: str, schema=None, **kwargs: Any) -> str:
        if schema is not None:
            structured = await self.llm_service.complete_structured(
                model=self._model,
                messages=[{"role": "user", "content": prompt}],
                response_model=schema,
                temperature=0.1,
            )
            return structured.model_dump_json()
        response = await self.llm_service.complete_text(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=1024,
            operation="stage3_quality_eval",
        )
        return response.text

    def get_model_name(self, *args, **kwargs) -> str:
        return self._model

    def supports_structured_outputs(self) -> bool | None:
        return True


class QualityChecker:
    def __init__(self, settings: AppSettings, llm_service: LiteLLMService):
        self.settings = settings
        self.llm_service = llm_service

    async def evaluate(
        self,
        *,
        skeleton: ChapterSkeleton,
        draft_text: str,
        style_samples: list[str],
        revision_notes: list[str] | None = None,
    ) -> QualityReport:
        try:
            metric = GEval(
                name="续写一致性",
                evaluation_params=[
                    LLMTestCaseParams.INPUT,
                    LLMTestCaseParams.ACTUAL_OUTPUT,
                    LLMTestCaseParams.CONTEXT,
                ],
                evaluation_steps=[
                    "Context 是原稿片段，Input 是章节骨架和作者的修订要求，Actual Output 是待评续写。"
                    "对照原文断点核查时间、人物位置、伤势和物件去向。区分事实和猜测。"
                    "未在片段中出现的过往情节不得推断为原文缺漏。",
                    "沿着续写内的动作检查因果。遇到无交代的时间跳跃、物件易手或与原文冲突的经历，"
                    "引用前后两处文字并说明矛盾。明确的事实冲突应判为需要修订。",
                    "逐条核对作者要求。篇幅以程序统计的汉字数为准，勿自行估算。区分人物故意说错、隐瞒和叙述者的事实错误。"
                    "对照骨架检查场景和伏笔是否真正推进。比较原稿和续写的对白、句式与节奏，"
                    "用中文写出具体优点和需要修改的位置。",
                ],
                model=LiteLLMDeepEvalModel(
                    self.llm_service,
                    self.settings.models.quality_model,
                ),
                threshold=self.settings.tuning.quality_threshold,
                async_mode=True,
                verbose_mode=False,
            )
            test_case = LLMTestCase(
                input=json.dumps({
                    "章节骨架": skeleton.model_dump(mode="json"),
                    "作者修订要求": revision_notes or [],
                    "续写汉字数": _chinese_char_count(draft_text),
                }, ensure_ascii=False),
                actual_output=draft_text,
                context=style_samples,
            )
            score = await metric.a_measure(test_case)
            verdict = "pass" if score >= self.settings.tuning.quality_threshold else "revise"
            reason = metric.reason or ""
            return QualityReport(
                score=score,
                verdict=verdict,
                reason=reason,
                issues=[reason] if verdict == "revise" and reason else [],
                used_deepeval=True,
            )
        except Exception:
            issues: list[str] = []
            skeleton_people = {
                name
                for scene in skeleton.scenes
                for name in scene.participants
                if name.strip()
            }
            if len(draft_text) < 800:
                issues.append("正文过短。")
            if skeleton_people and not any(name in draft_text for name in skeleton_people):
                issues.append("正文未覆盖骨架中的主要角色。")
            return QualityReport(
                score=None,
                verdict="revise" if issues else "unavailable",
                reason="模型评审未完成，仅检查了篇幅和主要角色。",
                issues=issues,
                used_deepeval=False,
            )
