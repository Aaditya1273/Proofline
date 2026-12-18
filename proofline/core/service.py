"""The only API the bot and the MCP server use. All rules (commit-first, ownership,
human-final decisions, rate limits, idempotency, privacy) are enforced here, not in handlers."""

import csv
import io
import logging
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from proofline.config import Settings
from proofline.core import calibration as cal
from proofline.core import updates
from proofline.core.pipeline import grade_note
from proofline.core.privacy import pseudonym_map, redact
from proofline.llm.prompts import PROMPT_VERSION
from proofline.llm.providers import LLM, Usage
from proofline.llm.schemas import Reason
from proofline.storage.repo import Repo

log = logging.getLogger(__name__)

Decision = Literal["accept", "override", "discard"]


class UserError(Exception):
    """Expected problem with a friendly message for the founder."""


class Service:
    def __init__(self, repo: Repo, llm: LLM, settings: Settings) -> None:
        self.repo, self.llm, self.s = repo, llm, settings

    # ---------- users ----------
    def get_user(self, uid: int) -> dict[str, Any] | None:
        return self.repo.get_user(uid)

    def save_profile(self, uid: int, **fields: str) -> None:
        self.repo.upsert_user(uid, **fields)

    def delete_my_data(self, uid: int) -> int:
        return self.repo.delete_user(uid)

    # ---------- logging evidence ----------
    async def log_voice(
        self, uid: int, audio: bytes, filename: str, source_key: str | None = None
    ) -> dict[str, Any]:
        if existing := self._existing(source_key, uid):
            return existing
        if len(audio) > self.s.max_audio_bytes:
            raise UserError("That voice note is too long. Please keep it under ~10 minutes.")
        self._check_rate(uid)
        usage = Usage()
        text = await self.llm.transcribe(audio, filename, usage)  # audio is never stored
        return await self.log_text(uid, text, source_key, usage=usage)

    async def log_text(
        self, uid: int, text: str, source_key: str | None = None, usage: Usage | None = None
    ) -> dict[str, Any]:
        """Analyse a note. Returns the PENDING view: the AI grade stays hidden (commit-first)."""
        if existing := self._existing(source_key, uid):
            return existing
        text = text.strip()
        if len(text) < 40:
            raise UserError(
                "That note is very short. Tell me what the customer actually said or did."
            )
        if usage is None:
            self._check_rate(uid)
            usage = Usage()
        text = text[: self.s.max_transcript_chars]
        user = self.repo.get_user(uid) or {}
        self.repo.upsert_user(uid)

        t0 = time.monotonic()
        g = await grade_note(
            self.llm, text, user.get("hypothesis", ""), user.get("target_customer", ""), usage
        )
        a = g.analysis
        names = pseudonym_map(a.people_names)
        label = next(iter(names.values()), None) or f"Customer {self.repo.count_evidence(uid) + 1}"

        def r(s: str) -> str:
            return redact(s, names)

        row = {
            "user_id": uid,
            "source_key": source_key,
            "language": a.language[:5],
            "transcript_redacted": r(text),
            "customer_label": label,
            "customer_role": r(a.customer_role),
            "problem": r(a.problem),
            "current_workaround": r(a.current_workaround),
            "signals": [r(x) for x in a.signals],
            "summary": [r(x) for x in a.summary[:3]],
            "first_pass_grade": g.first_pass_grade,
            "ai_grade": g.final_grade,
            "biases": [{"flag": b.flag, "quote": r(b.quote)} for b in a.biases],
            "reasons": [Reason(claim=r(x.claim), quote=r(x.quote)).model_dump() for x in a.reasons],
            "next_question": r(a.next_question),
            "hypothesis_relation": a.hypothesis_relation,
            "critic_changes": g.critic_changes,
            "unverified_quotes": g.unverified_quotes,
            "prompt_version": PROMPT_VERSION,
            "model_id": ",".join(dict.fromkeys(usage.models)),
            "llm_calls": usage.calls,
            "tokens_used": usage.total_tokens,
            "latency_ms": int((time.monotonic() - t0) * 1000),
        }
        try:
            eid = self.repo.insert_evidence(row)
        except sqlite3.IntegrityError:  # same message raced in twice
            if existing := self._existing(source_key, uid):
                return existing
            raise
        log.info("evidence=%d calls=%d tokens=%d", eid, usage.calls, usage.total_tokens)
        return self.view(self._owned(eid, uid))

    # ---------- the human checkpoint ----------
    def rate(self, uid: int, eid: int, founder_grade: int) -> dict[str, Any]:
        """Founder commits to a grade. Only after this does the AI grade become visible."""
        if not 1 <= founder_grade <= 5:
            raise UserError("Pick a grade from 1 to 5.")
        e = self._owned(eid, uid)
        if e["founder_grade"] is None:
            self.repo.update_evidence(eid, founder_grade=founder_grade)
        return self.view(self._owned(eid, uid))

    def decide(self, uid: int, eid: int, decision: Decision, reason: str = "") -> dict[str, Any]:
        e = self._owned(eid, uid)
        if e["founder_grade"] is None:
            raise UserError("Rate the evidence yourself first, then decide.")
        if e["status"] != "pending":
            raise UserError("You already decided on this one.")
        status = {"accept": "accepted", "override": "overridden", "discard": "discarded"}[decision]
        if decision == "override" and len(reason.strip()) < 3:
            raise UserError("Overrides need a one-line reason, so future-you knows why.")
        self.repo.update_evidence(
            eid,
            status=status,
            override_reason=reason.strip() or None,
            decided_at=datetime.now(UTC).isoformat(),
        )
        return self.view(self._owned(eid, uid))

    @staticmethod
    def view(e: dict[str, Any]) -> dict[str, Any]:
        """What may be shown. Before the founder rates, everything evaluative is withheld."""
        base = {
            k: e[k]
            for k in ("id", "created_at", "customer_label", "customer_role", "summary", "status")
        }
        base["founder_grade"] = e["founder_grade"]
        if e["founder_grade"] is None:
            base["ai_grade"] = "hidden until you rate it (commit-first)"
            return base
        keys = (
            "ai_grade",
            "reasons",
            "biases",
            "next_question",
            "hypothesis_relation",
            "critic_changes",
            "unverified_quotes",
            "override_reason",
            "problem",
            "current_workaround",
            "signals",
        )
        return base | {k: e[k] for k in keys}

    # ---------- retention + output ----------
    def calibration(self, uid: int) -> dict[str, Any]:
        rows = self.repo.list_evidence(
            uid, limit=self.s.calibration_window, status=("accepted", "overridden")
        )
        c = cal.calibration([(r["founder_grade"], r["ai_grade"]) for r in rows])
        all_rows = self.repo.list_evidence(uid, limit=10_000)
        days = {datetime.fromisoformat(r["created_at"]).date() for r in all_rows}
        decided = [r for r in all_rows if r["status"] in ("accepted", "overridden")]
        weeks = []
        for w in range(4):  # last 4 weeks, most recent first
            end = datetime.now(UTC) - timedelta(weeks=w)
            start = end - timedelta(weeks=1)
            in_w = [r for r in decided if start <= datetime.fromisoformat(r["created_at"]) < end]
            weeks.append(cal.calibration([(r["founder_grade"], r["ai_grade"]) for r in in_w]).score)
        grades = [updates.effective_grade(r) for r in decided]
        return {
            "score": c.score,
            "rated_items": c.n,
            "direction": c.direction,
            "mean_gap": c.mean_gap,
            "interpretation": cal.interpret(c),
            "streak_days": cal.streak(days, datetime.now(UTC).date()),
            "weekly_scores": weeks,
            "strong_4_5": sum(g >= 4 for g in grades),
            "weak_1_2": sum(g <= 2 for g in grades),
            "total_logged": len(all_rows),
        }

    def list_evidence(self, uid: int, limit: int = 10, offset: int = 0) -> list[dict[str, Any]]:
        return [
            self.view(e) for e in self.repo.list_evidence(uid, limit=min(limit, 50), offset=offset)
        ]

    async def weekly_update(self, uid: int) -> str:
        since = (datetime.now(UTC) - timedelta(days=7)).isoformat()
        items = self.repo.list_evidence(
            uid, limit=50, status=("accepted", "overridden"), since=since
        )
        if not items:
            return "No validated evidence this week yet. Log a conversation and Accept or Override it first."
        user = self.repo.get_user(uid) or {}
        upd = await updates.draft(self.llm, items, user.get("startup_name", ""), Usage())
        return updates.render(upd, len(items))

    def export_markdown(self, uid: int) -> str:
        rows = self.repo.list_evidence(uid, limit=10_000)
        out = ["# Proofline evidence ledger", ""]
        for e in rows:
            g = "-" if e["status"] in ("pending", "discarded") else updates.effective_grade(e)
            out += [
                (
                    f"## #{e['id']} {e['customer_label']} ({e['customer_role'] or 'role unknown'}) "
                    f"{e['created_at'][:10]}"
                ),
                (
                    f"- Status: {e['status']} | Final grade: {g} | AI: {e['ai_grade']} | "
                    f"You: {e['founder_grade'] or '-'}"
                ),
                f"- Problem: {e['problem']}",
                f"- Workaround: {e['current_workaround'] or '-'}",
                *(f'- Evidence: {x["claim"]} — "{x["quote"]}"' for x in e["reasons"]),
                *(f'- Bias: {b["flag"]} — "{b["quote"]}"' for b in e["biases"]),
                *([f"- Override reason: {e['override_reason']}"] if e["override_reason"] else []),
                "",
            ]
        return "\n".join(out)

    def export_csv(self, uid: int) -> str:
        cols = [
            "id",
            "created_at",
            "customer_label",
            "customer_role",
            "problem",
            "current_workaround",
            "ai_grade",
            "founder_grade",
            "status",
            "override_reason",
            "hypothesis_relation",
        ]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(self.repo.list_evidence(uid, limit=10_000))
        return buf.getvalue()

    # ---------- helpers ----------
    def _owned(self, eid: int, uid: int) -> dict[str, Any]:
        e = self.repo.get_evidence(eid)
        if e is None or e["user_id"] != uid:
            raise UserError("I can't find that evidence item.")
        return e

    def _existing(self, source_key: str | None, uid: int) -> dict[str, Any] | None:
        """Idempotency: the same Telegram message processed twice returns the first result."""
        if source_key and (e := self.repo.evidence_by_source(source_key)) and e["user_id"] == uid:
            return self.view(e)
        return None

    def _check_rate(self, uid: int) -> None:
        if self.repo.count_recent(uid, timedelta(hours=1)) >= self.s.user_items_per_hour:
            raise UserError("You've logged a lot this hour. Take a breath and try again in a bit.")
