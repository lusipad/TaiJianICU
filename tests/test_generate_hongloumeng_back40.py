import pytest

from scripts.generate_hongloumeng_back40 import (
    BackFortyPlan,
    ChapterPlan,
    chapter_heading,
    extract_json_object,
    int_to_chinese,
    quality_issues,
    validate_plan,
)


def build_plan() -> BackFortyPlan:
    return BackFortyPlan(
        creative_direction="独立收束",
        ending_design="归结石头",
        chapters=[
            ChapterPlan(
                chapter_number=number,
                title=f"旧事第{number}层 新愁又一重",
                purpose="推进旧事",
                must_happen=["推进伏线", "留下后果"],
                ending_hook="承接下回",
            )
            for number in range(81, 121)
        ],
    )


def test_int_to_chinese_and_heading() -> None:
    assert int_to_chinese(81) == "八十一"
    assert int_to_chinese(100) == "一百"
    assert int_to_chinese(120) == "一百二十"
    assert chapter_heading(82, "第八十二回 旧事重提") == "第八十二回　旧事重提"


def test_extract_and_validate_plan() -> None:
    plan = build_plan()
    payload = extract_json_object(f"```json\n{plan.model_dump_json()}\n```")
    parsed = BackFortyPlan.model_validate(payload)
    validate_plan(parsed)
    parsed.chapters.pop()
    with pytest.raises(ValueError, match="81-120"):
        validate_plan(parsed)


def test_quality_issues_checks_heading_length_and_meta_text() -> None:
    empty_issues = quality_issues("", 82)
    assert "首行缺少章回体回目" in empty_issues
    assert any("正文过短" in item for item in empty_issues)

    short = "第八十二回　旧事重提\n\n作为AI，这是正文。"
    issues = quality_issues(short, 82)
    assert any("正文过短" in item for item in issues)
    assert any("模型说明语" in item for item in issues)

    complete = "第八十二回　旧事重提\n\n" + "宝玉听了，低头不语。" * 700
    assert quality_issues(complete, 82) == []
