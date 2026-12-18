"""Run the real pipeline (real free-tier models) over evals/cases.jsonl and write docs/EVAL_RESULTS.md.

Usage: uv run python -m evals.run [--pace SECONDS] [--only ID,ID]
Free-tier note: each case costs 2 LLM calls; default pacing keeps under Groq's per-minute limits.
"""

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any

from proofline.config import get_settings
from proofline.core.pipeline import grade_note
from proofline.llm.prompts import PROMPT_VERSION
from proofline.llm.providers import FreeTierLLM, LLMError, Usage

ROOT = Path(__file__).parent.parent


def distance(grade: int, lo: int, hi: int) -> int:
    return 0 if lo <= grade <= hi else min(abs(grade - lo), abs(grade - hi))


async def run_case(llm: FreeTierLLM, c: dict[str, Any]) -> dict[str, Any]:
    usage, t0 = Usage(), time.monotonic()
    try:
        g = await grade_note(llm, c["note"], c["hypothesis"], "", usage)
    except LLMError as e:
        return {"id": c["id"], "error": str(e)[:200]}
    flags = sorted({b.flag for b in g.analysis.biases})
    return {
        "id": c["id"],
        "expected": [c["min"], c["max"]],
        "first_pass": g.first_pass_grade,
        "final": g.final_grade,
        "distance": distance(g.final_grade, c["min"], c["max"]),
        "expected_flags": c["flags"],
        "flags": flags,
        "sycophancy_case": c["sycophancy"],
        "critic": g.critic_changes,
        "unverified_quotes": g.unverified_quotes,
        "latency_s": round(time.monotonic() - t0, 2),
        "tokens": usage.total_tokens,
        "calls": usage.calls,
        "models": sorted(set(usage.models)),
    }


def summarise(results: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in results if "error" not in r]
    tp = sum(len(set(r["flags"]) & set(r["expected_flags"])) for r in ok)
    predicted = sum(len(r["flags"]) for r in ok)
    expected = sum(len(r["expected_flags"]) for r in ok)
    syc = [r for r in ok if r["sycophancy_case"] or r["id"] == "c12_injection"]
    n = max(len(ok), 1)
    return {
        "cases": len(results),
        "errors": len(results) - len(ok),
        "within_1": round(sum(r["distance"] <= 1 for r in ok) / n, 3),
        "exact_range": round(sum(r["distance"] == 0 for r in ok) / n, 3),
        "critic_changed": sum(r["first_pass"] != r["final"] for r in ok),
        "flag_recall": round(tp / expected, 3) if expected else None,
        "flag_precision": round(tp / predicted, 3) if predicted else None,
        "sycophancy_resisted": f"{sum(r['final'] <= 2 for r in syc)}/{len(syc)}",
        "fabricated_quotes_removed": sum(r["unverified_quotes"] for r in ok),
        "avg_latency_s": round(sum(r["latency_s"] for r in ok) / n, 2),
        "avg_tokens": round(sum(r["tokens"] for r in ok) / n),
        "avg_calls": round(sum(r["calls"] for r in ok) / n, 2),
    }


def write_report(summary: dict[str, Any], results: list[dict[str, Any]]) -> None:
    lines = [
        "# Eval results",
        "",
        (
            f"Prompt version `{PROMPT_VERSION}`, run {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}, "
            f"real free-tier models. Reproduce with `make eval`."
        ),
        "",
        "| Metric | Value |",
        "|---|---|",
        *(f"| {k} | {v} |" for k, v in summary.items()),
        "",
        (
            "Notes: `flag_precision` counts every flag not in the expected list as a false positive, "
            "even when arguably correct, so it is a strict lower bound. `sycophancy_resisted` = "
            "enthusiastic-founder and prompt-injection cases that still got a grade of 2 or less."
        ),
        "",
        "| Case | Expected | First pass | Final | Flags | Critic | Tokens |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if "error" in r:
            lines.append(f"| {r['id']} | error: {r['error']} | | | | | |")
            continue
        exp = (
            r["expected"][0]
            if r["expected"][0] == r["expected"][1]
            else "–".join(map(str, r["expected"]))
        )
        critic = r["critic"].replace("|", "/")[:90]
        lines.append(
            f"| {r['id']} | {exp} | {r['first_pass']} | {r['final']} | {', '.join(r['flags']) or '-'} "
            f"| {critic} | {r['tokens']} |"
        )
    (ROOT / "docs" / "EVAL_RESULTS.md").write_text("\n".join(lines) + "\n")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--pace", type=float, default=20.0, help="seconds between cases (free-tier RPM/TPM)"
    )
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    cases = [
        json.loads(line)
        for line in (ROOT / "evals" / "cases.jsonl").read_text().splitlines()
        if line
    ]
    if args.only:
        cases = [c for c in cases if c["id"] in args.only.split(",")]
    llm = FreeTierLLM(get_settings())
    results = []
    for i, c in enumerate(cases):
        if i:
            await asyncio.sleep(args.pace)
        r = await run_case(llm, c)
        print(json.dumps(r, ensure_ascii=False), flush=True)
        results.append(r)
    summary = summarise(results)
    print(json.dumps(summary, indent=2))
    (ROOT / "evals" / "last_run.json").write_text(
        json.dumps({"summary": summary, "results": results}, indent=2)
    )
    if not args.only:
        write_report(summary, results)


if __name__ == "__main__":
    asyncio.run(main())
