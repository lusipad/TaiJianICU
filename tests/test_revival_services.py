from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from config.settings import AppSettings
from core.models.arc_outline import ArcOutline
from core.models.skeleton import ChapterSkeleton, SceneNode
from core.models.lorebook import LorebookBundle, LorebookEntry
from core.models.story_state import CharacterCard, StoryThread, StoryWorldState
from core.models.style_profile import ExtractionSnapshot, StyleProfile
from core.models.world_model import WorldModel
from core.models.revival import (
    BlindChallenge,
    BlindChallengeRating,
    BlindJudgeDecision,
    BlindJudgeReport,
    BlindJudgeRound,
    DirectorIntentTranslation,
    WorkSkill,
)
from pipeline.revival import (
    BlindChallengeBuilder,
    BlindJudge,
    ChapterSplitter,
    CleanProseGate,
    DirectorIntentInternalizer,
    RevivalArcPlanner,
    RevivalDiagnosisBuilder,
    RevivalWorkspaceBuilder,
    SourceVoiceGate,
    StyleBibleBuilder,
    TrustReportBuilder,
    WorkSkillBuilder,
    digest_payload,
)
from pipeline.stage3_generation.quality_checker import QualityChecker, QualityReport


class _FakeBlindJudgeLLM:
    def __init__(self, decision: BlindJudgeDecision):
        self.decision = decision
        self.messages = []

    async def complete_structured(self, **kwargs):
        self.messages = kwargs["messages"]
        return self.decision


class _FakeDirectorLLM:
    def __init__(self, payload=None, error: Exception | None = None):
        self.payload = payload
        self.error = error
        self.kwargs = None

    async def complete_structured(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.payload


def _snapshot() -> ExtractionSnapshot:
    return ExtractionSnapshot(
        style_profile=StyleProfile(
            narrative_person="第三人称",
            pacing="慢热压迫",
            tone_keywords=["冷峻", "悬疑"],
            sentence_rhythm="短句后接长句",
            dialogue_style="克制",
            signature_devices=["章末留钩子"],
            taboo_patterns=["不要突然揭底"],
            summary="雨夜悬疑感强",
        ),
        story_state=StoryWorldState(
            title="雨夜追魂",
            summary="旧案重启",
            world_rules=["义庄旧案不能直接公开"],
            main_characters=[
                CharacterCard(
                    name="沈照",
                    personality_traits=["谨慎"],
                    speech_style="话少，句子短",
                )
            ],
            active_conflicts=["尾随者逼近"],
            unresolved_threads=[
                StoryThread(id="T001", description="黑玉去向", introduced_at=1)
            ],
        ),
    )


def test_work_skill_builder_reuses_snapshot_world_and_lorebook() -> None:
    work_skill = WorkSkillBuilder().build(
        snapshot=_snapshot(),
        world_model=WorldModel(power_system_rules=["义庄旧案不能直接公开", "黑玉规则稳定"]),
        lorebook=LorebookBundle(
            entries=[
                LorebookEntry(
                    entry_id="L001",
                    title="黑玉",
                    content="黑玉不能突然完整出现。",
                )
            ]
        ),
        source_digest="abc123",
    )

    assert work_skill.work_title == "雨夜追魂"
    assert "叙事人称：第三人称" in work_skill.voice_rules
    assert work_skill.character_voice_map[0].character_name == "沈照"
    assert work_skill.world_rules == ["义庄旧案不能直接公开", "黑玉规则稳定"]
    assert work_skill.open_threads == ["T001: 黑玉去向"]
    assert work_skill.evidence_refs[0].source == "L001"


def test_revival_arc_planner_returns_three_stable_options() -> None:
    snapshot = _snapshot()
    snapshot.story_state.major_relationships = ["沈照仍然怀疑顾行舟的来意"]
    work_skill = WorkSkillBuilder().build(
        snapshot=snapshot,
        world_model=WorldModel(),
        lorebook=LorebookBundle(),
        source_digest="abc123",
    )

    options = RevivalArcPlanner().plan_options(
        work_skill=work_skill,
        snapshot=snapshot,
        world_model=WorldModel(),
        arc_outline=ArcOutline(
            arc_id="arc_0001_0001",
            arc_theme="旧案发酵",
            arc_goal="逼近黑玉真相",
            chapters_span=[1, 1],
        ),
    )

    assert [item.id for item in options.options] == [
        "arc_conservative",
        "arc_emotional",
        "arc_pressure_turn",
    ]
    assert [option.must_happen for option in options.options] == [
        ["黑玉去向"], ["沈照仍然怀疑顾行舟的来意"], ["尾随者逼近"],
    ]
    assert digest_payload(options.model_dump(mode="json"))


def test_revival_diagnosis_and_blind_challenge_builders() -> None:
    gate_result = CleanProseGate().check("沈照站在义庄门口。")
    diagnosis = RevivalDiagnosisBuilder().build(
        gate_result=gate_result,
        retry_count=0,
    )
    challenge = BlindChallengeBuilder().build("沈照站在义庄门口。" * 200, target_chars=1000)

    assert diagnosis.status == "pass"
    assert diagnosis.voice_fit is None
    assert diagnosis.plot_alignment is None
    assert diagnosis.character_fit is None
    assert challenge.excerpt_char_count == 1000
    assert challenge.source_label_hidden is True


def test_trust_report_builder_marks_pass_warning_and_fail() -> None:
    pass_manifest = SimpleNamespace(
        status="completed",
        chapters=[
            SimpleNamespace(
                chapter_number=2,
                status="completed",
                quality_report=QualityReport(score=0.9, verdict="pass"),
            )
        ],
    )
    blind_report = BlindJudgeReport(
        status="pass",
        rounds=[
            BlindJudgeRound(
                round_number=1,
                generated_excerpt_id="A",
                decision=BlindJudgeDecision(suspected_excerpt_id="B", confidence=0.2),
                passed=True,
            )
        ],
    )
    builder = TrustReportBuilder()
    diagnosis = RevivalDiagnosisBuilder().build(
        gate_result=CleanProseGate().check("沈照站在义庄门口。" * 200),
        retry_count=0,
    )

    pass_report = builder.build(
        manifest=pass_manifest,
        diagnosis=diagnosis,
        blind_judge_report=blind_report,
        blind_challenge=BlindChallenge(excerpt_text="沈照站在雨里。", excerpt_char_count=7),
    )
    warning_report = builder.build(
        manifest=SimpleNamespace(
            status="completed_with_warnings",
            chapters=[
                SimpleNamespace(
                    chapter_number=2,
                    status="completed_with_warnings",
                    quality_report=QualityReport(score=0.5, verdict="revise", issues=["短章"]),
                )
            ],
        ),
        diagnosis=diagnosis,
        blind_judge_report=blind_report,
    )
    fail_report = builder.build(
        manifest=pass_manifest,
        diagnosis=diagnosis.model_copy(update={"status": "fail", "failure_reasons": ["clean prose 未过"]}),
        blind_judge_report=blind_report.model_copy(update={"status": "fail"}),
    )

    assert pass_report.status == "pass"
    assert next(check for check in pass_report.checks if check.id == "human_blind_rating").status == "not_ready"
    assert warning_report.status == "warning"
    assert fail_report.status == "fail"
    assert pass_report.revision_notes == []
    assert any("章节质量" in note for note in warning_report.revision_notes)
    assert any("作者声口" in note for note in fail_report.revision_notes)
    assert any(check.id == "quality_report" for check in warning_report.checks)


def test_trust_report_builder_warns_on_empty_human_rating() -> None:
    manifest = SimpleNamespace(
        status="completed",
        chapters=[
            SimpleNamespace(
                chapter_number=2,
                status="completed",
                quality_report=QualityReport(score=0.9, verdict="pass"),
            )
        ],
    )
    blind_report = BlindJudgeReport(
        status="pass",
        rounds=[
            BlindJudgeRound(
                round_number=1,
                generated_excerpt_id="A",
                decision=BlindJudgeDecision(suspected_excerpt_id="B", confidence=0.2),
                passed=True,
            )
        ],
    )
    diagnosis = RevivalDiagnosisBuilder().build(
        gate_result=CleanProseGate().check("沈照站在义庄门口。" * 200),
        retry_count=0,
    )

    report = TrustReportBuilder().build(
        manifest=manifest,
        diagnosis=diagnosis,
        blind_judge_report=blind_report,
        blind_challenge=BlindChallenge(
            excerpt_text="沈照站在雨里。",
            excerpt_char_count=7,
            ratings=BlindChallengeRating(notes="只写了备注，没有给分。"),
        ),
    )

    human_check = next(check for check in report.checks if check.id == "human_blind_rating")
    assert report.status == "warning"
    assert human_check.status == "warning"
    assert human_check.observed == "人工评分已提交，但没有可用分数。"
    assert any("人工盲测评分" in note for note in report.revision_notes)


async def test_director_intent_internalizer_uses_llm_result() -> None:
    llm = _FakeDirectorLLM(
        DirectorIntentTranslation(
            raw_intent="关系变化",
            internalized_actions=["旧物触发二人言语有异"],
            scene_constraints=["旁人传话，不直写解释"],
            forbidden_leaks=["关系变化"],
            style_register=["话少"],
            status="generated",
        )
    )
    internalizer = DirectorIntentInternalizer(AppSettings(), llm)  # type: ignore[arg-type]

    result = await internalizer.internalize(
        raw_intent="关系变化",
        work_skill=WorkSkill(source_digest="abc", generated_at=datetime.now(timezone.utc)),
    )

    assert result.status == "generated"
    assert result.internalized_actions == ["旧物触发二人言语有异"]
    assert llm.kwargs["model"] == AppSettings().models.plot_model


async def test_director_intent_internalizer_falls_back_and_cleans_modern_terms() -> None:
    internalizer = DirectorIntentInternalizer(AppSettings(), _FakeDirectorLLM(error=RuntimeError("boom")))  # type: ignore[arg-type]

    result = await internalizer.internalize(raw_intent="推进人物弧光和心理压力")

    assert result.status == "fallback"
    assert "人物弧光" in result.forbidden_leaks
    assert all("人物弧光" not in item for item in result.internalized_actions)
    assert all("心理压力" not in item for item in result.scene_constraints)


def test_chapter_splitter_detects_hui_headings() -> None:
    text = (
        "第八十回 美香菱屈受贪夫棒 王道士胡诌妒妇方\n"
        "却说香菱听了，只低头不语。\n"
        "第八十一回 占旺相四美钓游鱼 奉严词两番入家塾\n"
        "话说宝玉病后初起。"
    )

    chapters = ChapterSplitter().split(text)

    assert [chapter.chapter_number for chapter in chapters] == [80, 81]
    assert chapters[0].title == "美香菱屈受贪夫棒 王道士胡诌妒妇方"
    assert "香菱" in chapters[0].text
    assert chapters[1].start_char > chapters[0].start_char


def test_chapter_splitter_supports_digit_sequence_chinese_numbers() -> None:
    text = (
        "第一零零回 旧事归真\n话说宝玉归来。\n"
        "第一二零回 石头记毕\n只见白茫茫一片。"
    )

    chapters = ChapterSplitter().split(text)

    assert [chapter.chapter_number for chapter in chapters] == [100, 120]


def test_chapter_splitter_falls_back_to_single_chapter() -> None:
    chapters = ChapterSplitter().split("沈照站在雨里。")

    assert len(chapters) == 1
    assert chapters[0].chapter_number == 1
    assert chapters[0].title == "全文"


def test_chapter_splitter_dedupes_adjacent_duplicate_headings() -> None:
    text = (
        "第四十五回 金蘭契互剖金蘭語\n"
        "第四十五回 金蘭契互剖金蘭語\n"
        "話說黛玉聽了，低頭不語。\n"
        "第四十六回 尷尬人難免尷尬事\n"
        "且說鴛鴦心中不願。"
    )

    chapters = ChapterSplitter().split(text)

    assert [chapter.chapter_number for chapter in chapters] == [45, 46]
    assert "黛玉" in chapters[0].text


def test_style_bible_builder_measures_voice_surface() -> None:
    text = "且说宝玉病后初起。谁知黛玉听了，冷笑道：“你又来哄我。”"

    style_bible = StyleBibleBuilder().build(text, work_title="红楼梦")

    assert style_bible.work_title == "红楼梦"
    assert "且说" in style_bible.narrative_patterns
    assert "安全感" in style_bible.forbidden_words
    assert style_bible.style_metrics.chinese_char_count > 0
    assert style_bible.style_metrics.avg_sentence_length > 0
    assert style_bible.style_metrics.dialogue_ratio > 0
    assert [card.character_name for card in style_bible.character_voice_cards] == ["宝玉", "黛玉"]


def test_voice_metrics_exclude_headings_and_distinguish_standalone_dialogue() -> None:
    metrics = StyleBibleBuilder().measure("第一章 下雨\n\n“走吧。”\n\n沈照说：“还早。”\n\n天亮了。")
    assert metrics.chinese_char_count == 10
    assert metrics.avg_paragraph_length == 3.33
    assert metrics.dialogue_only_ratio == 0.5
    assert metrics.avg_quote_length == 2
    assert metrics.dialogue_ratio == 0.4
    narrative = StyleBibleBuilder().measure("天亮了。")
    assert narrative.avg_quote_length == 0
    assert "对白" not in narrative.rhythm_summary()


def test_source_voice_gate_flags_short_modern_candidate_against_chapter_baseline() -> None:
    source = "\n\n".join(
        [
            f"第{number}回 旧事\n话说宝玉进来，笑道：“你且听我说。”"
            + "众人一面说笑，一面看那阶前花影。" * 80
            for number in ("一", "二", "三")
        ]
    )
    gate = SourceVoiceGate.from_source_text(source)

    result = gate.check("本章推进宝玉的人物弧光。众人沉默。")

    assert not result.passed
    assert {"source_baseline_too_short", "chapter_meta"} <= {hit.code for hit in result.hits}


def test_source_voice_gate_flags_explanatory_prose_drift() -> None:
    source = "\n\n".join(
        [
            f"第{number}回 旧事\n话说宝玉进来，笑道：“你且听我说。”"
            + "众人一面说笑，一面看那阶前花影。" * 120
            for number in ("一", "二", "三")
        ]
    )
    candidate = (
        "话说宝玉站在芙蓉花下，像是听见远处有人低语，像是那些字句活了过来。"
        "他心中有一种说不清道不明的滋味，又像是看见命运正在一步一步变成现实。"
        "这现实不是晴雯一个人的现实，而是园中女儿共同的现实。"
    ) * 20
    gate = SourceVoiceGate.from_source_text(source)

    result = gate.check(candidate)

    assert not result.passed
    assert "explanatory_prose_drift" in {hit.code for hit in result.hits}


def test_revival_workspace_builder_creates_serializable_artifacts() -> None:
    text = "第八十回 旧事\n且说宝玉病后初起。\n第八十一回 新章\n话说黛玉低头不语。"

    artifacts = RevivalWorkspaceBuilder().build(text, work_title="红楼梦")

    assert artifacts.source_digest
    assert len(artifacts.chapters) == 2
    assert artifacts.style_bible.work_title == "红楼梦"
    assert artifacts.model_dump(mode="json")["chapters"][0]["chapter_number"] == 80


def test_blind_challenge_builder_mixes_generated_and_canon_excerpts() -> None:
    source = (
        "第八十回 旧事\n" + "且说宝玉病后初起。" * 20 + "\n"
        "第八十一回 新章\n" + "谁知黛玉听了冷笑。" * 20 + "\n"
        "第八十二回 又章\n" + "原来袭人早在房中。" * 20
    )
    chapters = ChapterSplitter().split(source)

    challenge = BlindChallengeBuilder().build(
        "生成正文。" * 20,
        target_chars=20,
        source_chapters=chapters,
    )

    assert len(challenge.excerpts) == 4
    assert {item.excerpt_id for item in challenge.excerpts} == {"A", "B", "C", "D"}
    assert challenge.generated_excerpt_id in {"A", "B", "C", "D"}
    assert all(item.source_note == "" for item in challenge.excerpts)


def test_blind_judge_marks_caught_generated_as_failure() -> None:
    challenge = BlindChallengeBuilder().build(
        "生成正文。" * 20,
        target_chars=20,
        source_text="原文片段。" * 80,
    )
    decision = BlindJudgeDecision(
        suspected_excerpt_id=challenge.generated_excerpt_id or "",
        confidence=0.9,
        reason="句法太现代",
        unlike_sentences=["生成正文"],
        rewrite_guidance=["减少现代短句"],
    )

    round_result = BlindJudge.evaluate_decision(
        challenge=challenge,
        decision=decision,
        round_number=1,
        confidence_threshold=0.6,
    )
    report = BlindJudge.report(rounds=[round_result], confidence_threshold=0.6)

    assert round_result.passed is False
    assert "句法太现代" in round_result.failure_reasons
    assert report.status == "fail"


def test_blind_judge_passes_low_confidence_identification() -> None:
    challenge = BlindChallengeBuilder().build(
        "生成正文。" * 20,
        target_chars=20,
        source_text="原文片段。" * 80,
    )
    decision = BlindJudgeDecision(
        suspected_excerpt_id=challenge.generated_excerpt_id or "",
        confidence=0.3,
    )

    round_result = BlindJudge.evaluate_decision(
        challenge=challenge,
        decision=decision,
        round_number=1,
        confidence_threshold=0.6,
    )

    assert round_result.passed is True
    assert round_result.failure_reasons == []


def test_trust_report_distinguishes_independent_self_and_unknown_reviewers() -> None:
    def description(report):
        trust = TrustReportBuilder().build(blind_judge_report=report)
        return next(check.observed for check in trust.checks if check.id == "blind_judge")

    assert "未记录" in description(BlindJudgeReport.model_validate({"status": "pass"}))
    self_review = BlindJudgeReport(status="pass", draft_model="openai/writer", quality_model="writer")
    assert "同模型自评" in description(self_review)
    review = self_review.model_copy(update={"quality_model": "openai/reader"})
    assert "独立盲评" in description(review)
    assert all(name in description(review) for name in ("openai/writer", "openai/reader"))


async def test_blind_judge_calls_llm_with_redacted_excerpts() -> None:
    challenge = BlindChallengeBuilder().build(
        "生成正文。" * 20,
        target_chars=20,
        source_text="原文片段。" * 80,
    )
    fake_llm = _FakeBlindJudgeLLM(
        BlindJudgeDecision(
            suspected_excerpt_id=challenge.generated_excerpt_id or "",
            confidence=0.95,
        )
    )
    judge = BlindJudge(AppSettings(), fake_llm)  # type: ignore[arg-type]
    style_bible = StyleBibleBuilder().build("且说宝玉病后初起。", work_title="红楼梦")

    result = await judge.judge(
        challenge=challenge,
        style_bible=style_bible,
        round_number=1,
    )

    assert result.passed is False
    assert fake_llm.messages
    prompt = fake_llm.messages[0]["content"]
    assert "source_note" not in prompt
    assert "generated_excerpt_id" not in prompt
    assert "红楼梦" not in prompt
    assert "style_metrics" not in prompt
    assert "excerpt_char_count" not in prompt
    assert len({item.text for item in challenge.excerpts}) == len(challenge.excerpts)


def test_plain_source_uses_distinct_chapter_windows_without_boundary_clues() -> None:
    source = "第一章 柜台\n开头" + "雨。" * 100 + "收尾\n第二章 夜路\n开头" + "风。" * 100 + "收尾"
    challenge = BlindChallengeBuilder().build(
        "第三章 来客\n开头" + "云。" * 100 + "收尾", source_text=source, target_chars=32,
    )
    assert len(challenge.excerpts) == 3
    assert {item.text for item in challenge.excerpts} == {(c + "。") * 31 + c for c in "雨风云"}
    assert all(not item.source_note for item in challenge.excerpts)


async def test_blind_judge_compares_two_chapters_without_title_or_length_clues() -> None:
    source = "第一章 雨夜\n" + "沈照推门。" * 9 + "\n第二章 来访\n" + "顾行舟问。" * 8
    chapters = ChapterSplitter().split(source)
    assert [chapter.chapter_number for chapter in chapters] == [1, 2]
    challenge = BlindChallengeBuilder().build(
        "## 第三章 破绽\n" + "沈照摇头。" * 12, target_chars=50, source_chapters=chapters,
    )
    assert len(challenge.excerpts) == 3
    assert {item.excerpt_char_count for item in challenge.excerpts} == {32}
    assert all("章" not in item.text for item in challenge.excerpts)
    fake_llm = _FakeBlindJudgeLLM(BlindJudgeDecision(suspected_excerpt_id="A"))
    await BlindJudge(AppSettings(), fake_llm).judge(
        challenge=challenge, style_bible=StyleBibleBuilder().build(source),
    )
    prompt = fake_llm.messages[0]["content"]
    assert prompt.count('"excerpt_id"') == 3
    assert "四段" not in prompt


def test_blind_challenge_resplits_archived_whole_manuscript_and_rejects_unknown_label() -> None:
    source = "第一章 雨夜\n" + "夜雨。" * 20 + "\n第二章 来访\n" + "天光。" * 20
    archived = ChapterSplitter().split("未分章的原稿")[0].model_copy(update={"text": source})
    challenge = BlindChallengeBuilder().build(
        "沈照一怔。" * 8, target_chars=30, source_chapters=[archived],
    )
    assert len(challenge.excerpts) == 3
    result = BlindJudge.evaluate_decision(
        challenge=challenge,
        decision=BlindJudgeDecision(suspected_excerpt_id="D", confidence=1),
        round_number=1,
        confidence_threshold=0.6,
    )
    assert BlindJudge.report(rounds=[result], confidence_threshold=0.6).status == "skipped"


async def test_blind_judge_does_not_pass_without_a_source_comparison() -> None:
    challenge = BlindChallengeBuilder().build("沈照将铜扣翻了过来。")
    judge = BlindJudge(AppSettings(), _FakeBlindJudgeLLM(BlindJudgeDecision(suspected_excerpt_id="A")))
    result = await judge.judge(
        challenge=challenge, style_bible=StyleBibleBuilder().build("孤篇。"),
    )
    assert judge.report(rounds=[result], confidence_threshold=0.6).status == "skipped"


def _skeleton() -> ChapterSkeleton:
    return ChapterSkeleton(
        chapter_number=3, chapter_theme="查账",
        scenes=[SceneNode(scene_type="调查", scene_purpose="查账", participants=["沈照"])],
    )


async def test_quality_verdict_keeps_positive_reason_out_of_revision_issues() -> None:
    prompts = []

    class Judge:
        async def complete_structured(self, *, response_model, messages, **kwargs):
            prompts.append(messages[0]["content"])
            return response_model(score=9, reason="情节前后连贯。")

    quality = await QualityChecker(AppSettings(), Judge()).evaluate(
        skeleton=_skeleton(), draft_text="沈照推门。", style_samples=["沈照看着他。"],
        revision_notes=["沈照故意说反日期，试探顾行舟。"],
    )
    assert "沈照故意说反日期，试探顾行舟。" in prompts[-1]
    assert '"续写汉字数": 4' in prompts[-1]
    assert quality.used_deepeval
    assert quality.verdict == "pass"
    assert quality.issues == []
    report = TrustReportBuilder().build(
        manifest=SimpleNamespace(chapters=[SimpleNamespace(quality_report=quality)]),
    )
    check = next(item for item in report.checks if item.id == "quality_report")
    assert check.status == "pass"
    assert "情节前后连贯。" in check.evidence


async def test_failed_evaluator_never_fabricates_a_score() -> None:
    class OfflineJudge:
        async def complete_structured(self, **kwargs):
            raise TimeoutError("offline")

    checker = QualityChecker(AppSettings(), OfflineJudge())
    quality = await checker.evaluate(skeleton=_skeleton(), draft_text="沈照推门。" * 200, style_samples=[])
    assert quality.score is None
    assert quality.verdict == "unavailable"
    assert quality.issues == []
    report = TrustReportBuilder().build(
        manifest=SimpleNamespace(chapters=[SimpleNamespace(quality_report=quality)]),
    )
    check = next(item for item in report.checks if item.id == "quality_report")
    assert check.status == "warning"
    assert "未评分" in check.observed
    short = await checker.evaluate(skeleton=_skeleton(), draft_text="很短。", style_samples=[])
    assert short.verdict == "revise"
    assert "正文过短。" in short.issues
