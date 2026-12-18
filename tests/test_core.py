from datetime import date, timedelta

from proofline.core.calibration import calibration, streak
from proofline.core.pipeline import enforce_critic_rules
from proofline.core.privacy import pseudonym_map, redact
from proofline.core.verify import quote_in_note, verify_analysis
from proofline.llm.schemas import Analysis, BiasFlag, CriticVerdict
from tests.conftest import ANALYSIS, NOTE


def test_calibration_math() -> None:
    assert calibration([]).score is None
    assert calibration([(3, 3), (5, 5)]).score == 100
    c = calibration([(5, 1), (5, 1)])  # max gap 4 -> 0
    assert c.score == 0 and "over-rate" in c.direction
    assert calibration([(2, 4)]).score == 50
    assert "under-rate" in calibration([(1, 3)]).direction


def test_streak() -> None:
    t = date(2026, 12, 18)
    assert streak(set(), t) == 0
    assert streak({t, t - timedelta(1), t - timedelta(2)}, t) == 3
    assert streak({t - timedelta(1), t - timedelta(2)}, t) == 2  # not yet logged today: kept
    assert streak({t, t - timedelta(2)}, t) == 1


def test_redaction_pseudonymises_and_strips_contacts() -> None:
    m = pseudonym_map(["Sarah Chen", "Tom"])
    out = redact(NOTE + " Mail sarah@bakery.fr. Tom agreed.", m)
    assert "Sarah" not in out and "Chen" not in out and "Tom" not in out
    assert "Customer A" in out and "Customer B" in out
    assert "12 34" not in out and "@" not in out


def test_fabricated_quotes_are_removed() -> None:
    a, removed = verify_analysis(Analysis.model_validate(ANALYSIS), NOTE)
    assert removed == 1
    assert [r.quote for r in a.reasons] == ["threw away 300 euros of bread", "fixing it in Excel"]
    assert quote_in_note("Threw away 300 euros, of bread!", NOTE)  # punctuation/case drift ok
    assert not quote_in_note("customer pre-ordered ten units", NOTE)


def test_fabricated_bias_quote_becomes_inferred() -> None:
    a = Analysis.model_validate(
        ANALYSIS | {"biases": [{"flag": "Leading Question", "quote": "nope"}]}
    )
    a, removed = verify_analysis(a, NOTE)
    assert removed == 2 and a.biases == [BiasFlag(flag="leading_question", quote="inferred")]


def test_critic_can_lower_but_not_raise_without_real_commitment() -> None:
    assert enforce_critic_rules(4, CriticVerdict(final_grade=2, changes="lenient"), NOTE)[0] == 2
    assert enforce_critic_rules(2, CriticVerdict(final_grade=5), NOTE)[0] == 2
    fake = CriticVerdict(final_grade=5, commitment_quote="signed an LOI")
    assert enforce_critic_rules(2, fake, NOTE)[0] == 2
    real = CriticVerdict(final_grade=5, commitment_quote="threw away 300 euros of bread")
    assert enforce_critic_rules(4, real, NOTE)[0] == 5
