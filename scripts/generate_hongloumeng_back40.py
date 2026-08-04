from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from config.settings import get_settings
from core.llm.litellm_client import LiteLLMService
from pipeline.revival import ChapterSplitter


_CHINESE_RE = re.compile(r"[\u4e00-\u9fff]")
_HEADING_RE = re.compile(r"^第[一二三四五六七八九十百零〇两0-9]+回")
_TITLE_PREFIX_RE = re.compile(r"^第[一二三四五六七八九十百零〇两0-9]+回[\s　]*")
_META_PHRASES = ("作为AI", "作为 AI", "续写要求", "创作说明", "以上正文", "以下是")


class ChapterPlan(BaseModel):
    chapter_number: int
    title: str
    purpose: str
    must_happen: list[str] = Field(min_length=2, max_length=5)
    threads_to_advance: list[str] = Field(default_factory=list)
    ending_hook: str


class BackFortyPlan(BaseModel):
    creative_direction: str
    ending_design: str
    chapters: list[ChapterPlan]


def int_to_chinese(number: int) -> str:
    if not 1 <= number <= 999:
        raise ValueError("仅支持 1 到 999。")
    digits = "零一二三四五六七八九"
    if number < 10:
        return digits[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        prefix = "十" if tens == 1 else f"{digits[tens]}十"
        return prefix + (digits[ones] if ones else "")
    hundreds, remainder = divmod(number, 100)
    if not remainder:
        return f"{digits[hundreds]}百"
    separator = "零" if remainder < 10 else ""
    return f"{digits[hundreds]}百{separator}{int_to_chinese(remainder)}"


def chapter_heading(chapter_number: int, title: str) -> str:
    normalized = _TITLE_PREFIX_RE.sub("", title.strip()).strip()
    return f"第{int_to_chinese(chapter_number)}回　{normalized}"


def extract_json_object(text: str) -> dict[str, object]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("模型响应中没有完整 JSON 对象。")
    return json.loads(text[start : end + 1])


def validate_plan(plan: BackFortyPlan) -> None:
    expected = list(range(81, 121))
    actual = [chapter.chapter_number for chapter in plan.chapters]
    if actual != expected:
        raise ValueError(f"总纲章节必须严格为 81-120，实际为：{actual}")
    if any(not chapter.title.strip() for chapter in plan.chapters):
        raise ValueError("总纲存在空回目。")


def quality_issues(text: str, chapter_number: int, minimum_chars: int = 4200) -> list[str]:
    stripped = text.strip()
    issues: list[str] = []
    first_line = stripped.splitlines()[0].strip() if stripped else ""
    if not _HEADING_RE.match(first_line):
        issues.append("首行缺少章回体回目")
    chinese_chars = len(_CHINESE_RE.findall(stripped))
    if chinese_chars < minimum_chars:
        issues.append(f"正文过短：{chinese_chars}/{minimum_chars} 个汉字")
    for phrase in _META_PHRASES:
        if phrase in stripped:
            issues.append(f"含模型说明语：{phrase}")
    if "```" in stripped or first_line.startswith("#"):
        issues.append("含 Markdown 包装")
    expected_prefix = f"第{int_to_chinese(chapter_number)}回"
    if first_line and not first_line.startswith(expected_prefix):
        issues.append(f"回目编号错误，应为{expected_prefix}")
    return issues


def _style_samples(front80: str) -> str:
    chapters = ChapterSplitter().split(front80)
    if len(chapters) < 3:
        return front80[-30000:]
    return "\n\n".join(f"{item.title}\n{item.text}" for item in chapters[-3:])


def _recent_chapters(output_dir: Path, chapter_number: int) -> str:
    sections: list[str] = []
    for number in range(max(81, chapter_number - 2), chapter_number):
        path = output_dir / f"chapter_{number}.md"
        if path.exists():
            text = path.read_text(encoding="utf-8")
            sections.append(text if number == chapter_number - 1 else text[-4000:])
    return "\n\n".join(sections)


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


async def create_plan(
    llm: LiteLLMService,
    *,
    model: str,
    front80: str,
    snapshot: str,
    chapter81: str,
) -> BackFortyPlan:
    schema = json.dumps(BackFortyPlan.model_json_schema(), ensure_ascii=False)
    prompt = f"""你是《红楼梦》后四十回的总纲作者。仅依据前八十回的伏线、判词、人物性情和第81回现有续文，独立规划第81至120回；不要复述或仿写通行程高本后四十回的具体情节与回目。

必须满足：
1. 恰好40回，chapter_number 从81连续到120，不重不漏。
2. 每回 title 是工整的双句回目，不含“第X回”前缀。
3. 全书有清楚的八段递进：园散、病深、家败、情断、群芳归位、宝玉悟迷；既照应太虚幻境判词，又让转折从家常琐事和礼法压力中发生。
4. 第81回已经写成，只为它补回目并把既成事实纳入后续，不得另改其情节。
5. 第120回真正收束全书，不再留下需要第121回解决的主线。
6. 只返回符合给定 JSON Schema 的 JSON 对象。

[JSON Schema]
{schema}

[前80回状态快照]
{snapshot}

[原著第78-80回风格与断点]
{_style_samples(front80)}

[已经写成的第81回]
{chapter81}
"""
    response = await llm.complete_text(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=16000,
        operation="hongloumeng_master_outline",
    )
    plan = BackFortyPlan.model_validate(extract_json_object(response.text))
    validate_plan(plan)
    return plan


def _generation_prompt(
    *,
    chapter: ChapterPlan,
    next_chapter: ChapterPlan | None,
    plan: BackFortyPlan,
    style_samples: str,
    recent_chapters: str,
) -> list[dict[str, str]]:
    heading = chapter_heading(chapter.chapter_number, chapter.title)
    arc_start = 81 + ((chapter.chapter_number - 81) // 5) * 5
    arc_chapters = [
        item
        for item in plan.chapters
        if arc_start <= item.chapter_number <= min(120, arc_start + 4)
    ]
    plan_context = json.dumps(
        {
            "creative_direction": plan.creative_direction,
            "ending_design": plan.ending_design,
            "current_arc": [item.model_dump(mode="json") for item in arc_chapters],
        },
        ensure_ascii=False,
    )
    next_context = (
        json.dumps(next_chapter.model_dump(mode="json"), ensure_ascii=False)
        if next_chapter
        else "本回即全书结局"
    )
    system = """你是曹雪芹原著前八十回声口的长篇章回小说续写者。你写的是独立新续，不抄用程高本后四十回句子。只写本回回目和正文，不解释写法，不输出 Markdown。"""
    user = f"""续写第{chapter.chapter_number}回。

[本回唯一允许的首行]
{heading}

[全书总纲]
{plan_context}

[本回计划]
{json.dumps(chapter.model_dump(mode="json"), ensure_ascii=False)}

[下一回承接]
{next_context}

[前八十回末三回原文样本]
{style_samples}

[最近三回续文]
{recent_chapters}

[硬性要求]
- 正文需有5000至7000个汉字，写成完整一回，不得用梗概凑数。
- 首行必须原样使用指定回目；其后空一行再写正文。
- 情节只推进本回计划，必须覆盖 must_happen，并给下一回留下自然接口。
- 人物称谓、礼法、银钱、节令、居处和行动权限须合乎前八十回。
- 多用对话、行止、旧物、饮食、景物和旁人口风显情，不直说主题、象征、心理机制或命运安排。
- 保留“话说、且说、原来、谁知、不觉、一面”等章回肌理，但开头不要机械重复最近三回。
- 诗词宁缺毋滥，不写现代词，不写作者说明；末句用章回体钩子，第120回则完整收束。
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


async def revise_chapter(
    llm: LiteLLMService,
    *,
    model: str,
    chapter: ChapterPlan,
    draft: str,
    issues: list[str],
) -> str:
    heading = chapter_heading(chapter.chapter_number, chapter.title)
    draft_instruction = (
        "初稿为空，请依据本回计划从头写成完整正文。"
        if not draft.strip()
        else "保持初稿的情节因果，直接重写为完整正文。"
    )
    prompt = f"""请直接重写下面这一回，使它通过全部检查。只输出回目和正文，不要解释。

[固定回目]
{heading}

[必须发生]
{json.dumps(chapter.must_happen, ensure_ascii=False)}

[本回计划]
{json.dumps(chapter.model_dump(mode="json"), ensure_ascii=False)}

[检查失败]
{json.dumps(issues, ensure_ascii=False)}

[重写要求]
- {draft_instruction}
- 写成5000至7000个汉字的完整章回正文。
- 首行原样使用固定回目，去掉所有 Markdown 和模型说明语。
- 用场面、对白、行止和物件补足，不用总结、回顾或重复开头凑字。

[待重写正文]
{draft}
"""
    response = await llm.complete_text(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=24000,
        operation=f"hongloumeng_chapter_{chapter.chapter_number}_revision",
    )
    return response.text.strip()


async def generate_chapter(
    llm: LiteLLMService,
    *,
    model: str,
    chapter: ChapterPlan,
    next_chapter: ChapterPlan | None,
    plan: BackFortyPlan,
    style_samples: str,
    recent_chapters: str,
) -> tuple[str, list[str]]:
    response = await llm.complete_text(
        model=model,
        messages=_generation_prompt(
            chapter=chapter,
            next_chapter=next_chapter,
            plan=plan,
            style_samples=style_samples,
            recent_chapters=recent_chapters,
        ),
        max_tokens=24000,
        operation=f"hongloumeng_chapter_{chapter.chapter_number}",
    )
    text = response.text.strip()
    for _ in range(2):
        issues = quality_issues(text, chapter.chapter_number)
        if not issues:
            return text, []
        text = await revise_chapter(
            llm,
            model=model,
            chapter=chapter,
            draft=text,
            issues=issues,
        )
    return text, quality_issues(text, chapter.chapter_number)


async def run(args: argparse.Namespace) -> None:
    settings = get_settings()
    if not settings.runtime_api_key and not settings.openai_api_key:
        raise RuntimeError("缺少运行时 API Key。")
    if settings.runtime_reasoning_effort != "medium":
        raise RuntimeError("本任务必须设置 TAIJIAN_REASONING_EFFORT=medium。")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_path = output_dir / "master_outline.json"
    manifest_path = output_dir / "generation_manifest.json"
    combined_path = output_dir / "hongloumeng_81_120.md"
    front80 = args.front80.read_text(encoding="utf-8")
    snapshot = args.snapshot.read_text(encoding="utf-8")
    chapter81_path = output_dir / "chapter_81.md"
    if not chapter81_path.exists():
        raise RuntimeError("缺少已经验证通过的 chapter_81.md。")

    llm = LiteLLMService(settings)
    manifest: dict[str, object] = (
        json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    )
    if plan_path.exists():
        plan = BackFortyPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
        validate_plan(plan)
    else:
        mark = llm.usage_mark()
        plan = await create_plan(
            llm,
            model=args.model,
            front80=front80,
            snapshot=snapshot,
            chapter81=chapter81_path.read_text(encoding="utf-8"),
        )
        plan_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        manifest["plan_usage"] = llm.usage_summary(mark).model_dump(mode="json")

    first_plan = plan.chapters[0]
    chapter81 = chapter81_path.read_text(encoding="utf-8").strip()
    if not _HEADING_RE.match(chapter81.splitlines()[0].strip()):
        chapter81_path.write_text(
            f"{chapter_heading(81, first_plan.title)}\n\n{chapter81}\n",
            encoding="utf-8",
        )

    manifest.update(
        {
            "model": args.model,
            "reasoning_effort": settings.runtime_reasoning_effort,
            "source": str(args.front80),
            "plan": str(plan_path),
            "chapters": manifest.get("chapters", {}),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    chapter_records = manifest["chapters"]
    assert isinstance(chapter_records, dict)

    samples = _style_samples(front80)
    for index, chapter in enumerate(plan.chapters[1:], start=1):
        output_path = output_dir / f"chapter_{chapter.chapter_number}.md"
        if output_path.exists() and not quality_issues(
            output_path.read_text(encoding="utf-8"), chapter.chapter_number
        ):
            print(f"[skip] 第{chapter.chapter_number}回已通过静态门。", flush=True)
            continue

        mark = llm.usage_mark()
        print(f"[write] 开始第{chapter.chapter_number}回。", flush=True)
        text, issues = await generate_chapter(
            llm,
            model=args.model,
            chapter=chapter,
            next_chapter=plan.chapters[index + 1] if index + 1 < len(plan.chapters) else None,
            plan=plan,
            style_samples=samples,
            recent_chapters=_recent_chapters(output_dir, chapter.chapter_number),
        )
        if issues:
            raise RuntimeError(f"第{chapter.chapter_number}回修订后仍未通过：{issues}")
        output_path.write_text(text.rstrip() + "\n", encoding="utf-8")
        chapter_records[str(chapter.chapter_number)] = {
            "path": str(output_path),
            "chinese_chars": len(_CHINESE_RE.findall(text)),
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "usage": llm.usage_summary(mark).model_dump(mode="json"),
        }
        manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
        _write_json(manifest_path, manifest)
        print(f"[done] 第{chapter.chapter_number}回，{chapter_records[str(chapter.chapter_number)]['chinese_chars']}字。", flush=True)

    missing = [
        number for number in range(81, 121) if not (output_dir / f"chapter_{number}.md").exists()
    ]
    if missing:
        raise RuntimeError(f"仍缺章节：{missing}")
    combined = "\n\n".join(
        (output_dir / f"chapter_{number}.md").read_text(encoding="utf-8").strip()
        for number in range(81, 121)
    )
    combined_path.write_text(combined + "\n", encoding="utf-8")
    manifest["status"] = "completed"
    manifest["combined_path"] = str(combined_path)
    manifest["completed_at"] = datetime.now(timezone.utc).isoformat()
    _write_json(manifest_path, manifest)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="生成《红楼梦》第81至120回独立续写。")
    parser.add_argument("--front80", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--model", default="openai/gpt-5.6-sol")
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(run(parse_args()))
