"""Calibration score and streak. Pure functions, no I/O."""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Calibration:
    score: int | None  # 0-100, None until there is data
    n: int
    mean_gap: float  # mean(founder - ai); > 0 means the founder over-rates
    direction: str


def calibration(pairs: list[tuple[int, int]]) -> Calibration:
    """pairs = [(founder_grade, ai_grade)], most recent first, already windowed."""
    if not pairs:
        return Calibration(None, 0, 0.0, "no data yet")
    n = len(pairs)
    mae = sum(abs(f - a) for f, a in pairs) / n
    gap = sum(f - a for f, a in pairs) / n
    if gap > 0.5:
        direction = "you tend to over-rate evidence"
    elif gap < -0.5:
        direction = "you tend to under-rate evidence"
    else:
        direction = "your ratings are well balanced"
    return Calibration(round(100 * (1 - mae / 4)), n, round(gap, 2), direction)


def streak(log_days: set[date], today: date) -> int:
    """Consecutive days with >= 1 log, ending today (or yesterday, so it isn't lost mid-day)."""
    day = today if today in log_days else today - timedelta(days=1)
    count = 0
    while day in log_days:
        count += 1
        day -= timedelta(days=1)
    return count


def interpret(c: Calibration) -> str:
    if c.score is None:
        return "Rate a few notes and your calibration score will appear here."
    if c.score >= 85:
        return "Sharp eye. Your instinct matches the evidence."
    if c.score >= 65:
        return "Getting there. Keep rating before you look."
    return "Big gap between gut and evidence. That's exactly what this is here to train."
