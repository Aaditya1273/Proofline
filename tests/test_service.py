import pytest

from proofline.config import Settings
from proofline.core.service import Service, UserError
from proofline.storage.repo import Repo
from tests.conftest import NOTE, FakeLLM

UID = 42


async def test_commit_first_hides_grade_until_founder_rates(svc: Service) -> None:
    v = await svc.log_text(UID, NOTE)
    assert "hidden" in str(v["ai_grade"])
    assert "reasons" not in v and "biases" not in v
    v = svc.rate(UID, v["id"], 5)
    assert v["ai_grade"] == 4 and v["reasons"] and v["founder_grade"] == 5


async def test_stored_data_is_redacted(svc: Service) -> None:
    v = await svc.log_text(UID, NOTE)
    e = svc.repo.get_evidence(v["id"])
    assert e is not None
    blob = str(e)
    assert "Sarah" not in blob and "12 34 56" not in blob
    assert e["customer_label"] == "Customer A"
    assert e["unverified_quotes"] == 1 and len(e["reasons"]) == 2


async def test_decision_rules(svc: Service) -> None:
    v = await svc.log_text(UID, NOTE)
    with pytest.raises(UserError, match="Rate"):
        svc.decide(UID, v["id"], "accept")
    svc.rate(UID, v["id"], 2)
    with pytest.raises(UserError, match="reason"):
        svc.decide(UID, v["id"], "override", "")
    assert (
        svc.decide(UID, v["id"], "override", "She already budgets for this")["status"]
        == "overridden"
    )
    with pytest.raises(UserError, match="already"):
        svc.decide(UID, v["id"], "accept")
    svc.rate(UID, v["id"], 5)  # re-rating after commit is ignored
    assert svc.view(svc._owned(v["id"], UID))["founder_grade"] == 2


async def test_idempotent_and_owned(svc: Service) -> None:
    a = await svc.log_text(UID, NOTE, source_key="tg:1:7")
    b = await svc.log_text(UID, NOTE, source_key="tg:1:7")
    assert a["id"] == b["id"] and svc.repo.count_evidence(UID) == 1
    with pytest.raises(UserError):
        svc.rate(999, a["id"], 3)


async def test_calibration_weekly_export_delete(svc: Service) -> None:
    v = await svc.log_text(UID, NOTE)
    svc.rate(UID, v["id"], 4)
    svc.decide(UID, v["id"], "accept")
    c = svc.calibration(UID)
    assert c["score"] == 100 and c["streak_days"] == 1 and c["strong_4_5"] == 1
    weekly = await svc.weekly_update(UID)
    assert "Invented LOI" not in weekly  # no grade-5 item -> commitments stripped
    assert "Waste is real" in weekly
    assert "Customer A" in svc.export_markdown(UID) and "ai_grade" in svc.export_csv(UID)
    assert svc.delete_my_data(UID) == 1 and svc.get_user(UID) is None


async def test_rate_limit_and_short_note(settings: Settings) -> None:
    svc = Service(
        Repo(":memory:"), FakeLLM(), settings.model_copy(update={"user_items_per_hour": 1})
    )
    with pytest.raises(UserError, match="short"):
        await svc.log_text(UID, "great call")
    await svc.log_text(UID, NOTE)
    with pytest.raises(UserError, match="hour"):
        await svc.log_text(UID, NOTE)


async def test_voice_is_transcribed_then_graded(svc: Service) -> None:
    v = await svc.log_voice(UID, b"OggS...", "voice.ogg", source_key="tg:1:9")
    assert v["customer_label"] == "Customer A"
    with pytest.raises(UserError, match="too long"):
        await svc.log_voice(UID, b"x" * (svc.s.max_audio_bytes + 1), "big.ogg")
