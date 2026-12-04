"""Tests for Policy RAG and Agentic Audit Copilot."""

from pathlib import Path

from backend.agent.copilot import AuditCopilot
from backend.agent.policy_rag import PolicyKnowledgeBase
from backend.analytics.engine import AuditEngine
from backend.data.db import ensure_database


def test_policy_rag_retrieves_relevant_sections():
    kb = PolicyKnowledgeBase()
    assert len(kb.chunks) >= 8

    hits = kb.search("split purchase order threshold structuring", top_k=2)
    assert len(hits) == 2
    assert any("Split-PO" in h["section"] or "Approval" in h["section"] for h in hits)


def test_copilot_investigations_produce_grounded_traces(tmp_path: Path):
    db_file = tmp_path / "agent_test.duckdb"
    ensure_database(db_file, force_rebuild=True)
    engine = AuditEngine(db_path=db_file)
    kb = PolicyKnowledgeBase()
    copilot = AuditCopilot(engine, kb)

    for prompt in [
        "Find duplicate invoice leakage and recommend controls",
        "Check for split purchase order structuring",
        "Summarize Segregation of Duties violations",
        "Explain Benford's Law results on AP invoices",
        "Give me an executive audit briefing",
    ]:
        res = copilot._run_local_agent(prompt)
        assert res["answer"]
        assert "INR" in res["answer"]
        assert len(res["tool_trace"]) >= 2
