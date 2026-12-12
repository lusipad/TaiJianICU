from __future__ import annotations

from pathlib import Path

from core.models.skeleton import ChapterSkeleton, SceneNode
from core.models.style_profile import StyleProfile
from pipeline.stage3_generation.style_sampler import StyleSampler


class _FailingRagStore:
    async def sample_passages(self, session_name: str, query: str) -> list[str]:
        raise AssertionError("source-backed style sampling must not query generated session RAG")


async def test_style_sampler_uses_source_text_before_session_rag() -> None:
    source_text = (
        "第一回 起首\n话说宝玉初入园中，只见花影重重。\n"
        "第二回 承接\n且说黛玉听了，冷笑道：“你又来哄我。”\n"
        "第三回 风起\n原来袭人早在房中，见他神色不定，便不言语。"
    )
    sampler = StyleSampler(_FailingRagStore())  # type: ignore[arg-type]
    skeleton = ChapterSkeleton(
        chapter_number=4,
        chapter_theme="风起",
        scenes=[
            SceneNode(
                scene_type="interior",
                participants=["宝玉"],
                scene_purpose="旧事重提",
            )
        ],
    )

    samples = await sampler.sample(
        "demo",
        skeleton,
        StyleProfile(tone_keywords=["风起"]),
        source_text=source_text,
    )

    assert samples
    assert all("AI" not in sample for sample in samples)


async def test_draft_samples_include_the_actual_breakpoint_of_the_two_chapter_novel() -> None:
    source = (Path(__file__).parents[1] / "data/input/sample_novel.txt").read_text(encoding="utf-8")
    skeleton = ChapterSkeleton(
        chapter_number=3,
        chapter_theme="黑玉",
        scenes=[SceneNode(scene_type="interior", scene_purpose="追查黑玉")],
    )
    samples = await StyleSampler(_FailingRagStore()).sample(
        "novel", skeleton, StyleProfile(), source_text=source,
    )
    assert "刀鞘上竟缠着一缕极细的黑线" in samples[0]
    assert samples[0].endswith("第三股势力，已经找上门了。")
    assert any("义庄门口" in sample for sample in samples)
    assert "沈照弯腰捡起铜扣" in samples[0]


def test_long_source_keeps_last_scene_in_a_bounded_context() -> None:
    text = "第一章 雨夜\n" + "风雨声。" * 1000 + "\n第二章 查账\n" + "算盘珠响。" * 1000 + "印就在上面。"
    excerpts = StyleSampler._sample_from_source_text(text, "查账")
    assert excerpts[0].endswith("印就在上面。")
    assert sum(map(len, excerpts)) <= 2400
