"""MCP server: the same service layer as the bot, for any MCP client (Claude Desktop, IDEs...).

Run: `uv run python -m proofline.mcp_server.server` (stdio). Commit-first is enforced by the
service, so an MCP client can't see the AI grade before submitting the founder's own grade.
"""

from typing import Any, Literal

from mcp.server import MCPServer

from proofline.app import build_service

mcp = MCPServer("proofline")
_svc = build_service()


@mcp.tool()
async def log_evidence(user_id: int, transcript: str) -> dict[str, Any]:
    """Analyse a customer-conversation note. Returns a summary; the AI grade stays hidden until
    the founder commits their own grade with grade_evidence (commit-first)."""
    return await _svc.log_text(user_id, transcript)


@mcp.tool()
def grade_evidence(user_id: int, evidence_id: int, founder_grade: int) -> dict[str, Any]:
    """Submit the founder's own 1-5 evidence grade. Reveals the AI grade, quoted reasons and biases."""
    return _svc.rate(user_id, evidence_id, founder_grade)


@mcp.tool()
def decide(
    user_id: int,
    evidence_id: int,
    decision: Literal["accept", "override", "discard"],
    reason: str = "",
) -> dict[str, Any]:
    """Record the founder's final decision. 'override' requires a one-line reason."""
    return _svc.decide(user_id, evidence_id, decision, reason)


@mcp.tool()
def get_calibration(user_id: int) -> dict[str, Any]:
    """Calibration score (0-100), tendency, streak and evidence mix for a founder."""
    return _svc.calibration(user_id)


@mcp.tool()
def list_evidence(user_id: int, limit: int = 10) -> list[dict[str, Any]]:
    """Most recent evidence items (evaluative fields hidden for unrated items)."""
    return _svc.list_evidence(user_id, limit)


@mcp.tool()
async def draft_weekly_update(user_id: int) -> str:
    """Draft an investor-style update from accepted/overridden evidence of the last 7 days only."""
    return await _svc.weekly_update(user_id)


if __name__ == "__main__":
    mcp.run()
