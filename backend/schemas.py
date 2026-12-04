"""Pydantic request and response schemas for AuditPulse AI API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CopilotQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1500, description="Natural-language audit or finance question")


class SqlQueryRequest(BaseModel):
    sql: str = Field(..., min_length=6, max_length=3000, description="Read-only SELECT/WITH DuckDB query")
    limit: int = Field(default=100, ge=1, le=500)


class PolicySearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=3, ge=1, le=8)
