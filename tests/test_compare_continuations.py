import pytest

from config.settings import AppSettings, ModelRoutes
from scripts.compare_continuations import Comparison, compare_pair, stable_choice, summarize


@pytest.mark.parametrize(
    "first,reverse,winner",
    [("A", "B", "before"), ("B", "A", "after"), ("A", "A", "uncertain"), ("tie", "A", "uncertain")],
)
def test_only_order_invariant_preferences_are_wins(first, reverse, winner):
    scores = {"voice": 8, "continuity": 7, "storytelling": 6}
    judgments = [
        Comparison(A=scores, B=scores, closer_voice=pick, better_chapter="tie", evidence="对白与叙述交替。")
        for pick in (first, reverse)
    ]
    assert stable_choice(judgments, "closer_voice") == winner
    assert stable_choice(judgments, "better_chapter") == "uncertain"


async def test_comparison_rejects_writer_as_judge_before_requesting_reviews():
    settings = AppSettings(models=ModelRoutes(draft_model="openai/writer", quality_model="writer"))
    with pytest.raises(ValueError, match="独立盲评"):
        await compare_pair(settings, "", "", "", 0)


def test_summary_restores_versions_and_counts_recognition_even_when_confidence_is_low():
    old = {"voice": 6, "continuity": 8, "storytelling": 8}
    new = {"voice": 9, "continuity": 8, "storytelling": 7}
    result = {
        "pair": 1,
        "overall_winner": "uncertain",
        "voice_winner": "after",
        "orders": [{"A_version": "before", "A": old, "B": new}, {"A_version": "after", "A": new, "B": old}],
        "detection": {
            "before": {"generated_excerpt_id": "A", "decision": {"suspected_excerpt_id": "A", "confidence": 0.3}},
            "after": {"generated_excerpt_id": "A", "decision": {"suspected_excerpt_id": "B"}},
        },
    }
    summary = summarize([result])
    assert summary["after"]["average"] == new
    assert summary["before"]["average"] == old
    assert summary["before"]["identified"] == 1
    assert summary["after"]["identified"] == 0
    assert summary["overall_wins"] == {"uncertain": 1}
