from typing import Any, Optional

from pydantic import BaseModel, Field


class DocumentCreate(BaseModel):
    title: str
    source: str
    content: str


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    source: Optional[str] = None
    content: Optional[str] = None


class SearchRequest(BaseModel):
    query: str
    limit: int = 3
    company: Optional[str] = None
    periods: Optional[list[str]] = None
    allowed_document_ids: Optional[list[int]] = None


class AskRequest(BaseModel):
    question: str
    limit: int = 3
    max_retries: int = Field(default=1, ge=0, le=3)


class WorkflowResearchRequest(BaseModel):
    question: str
    limit: int = Field(default=5, ge=1, le=10)
    max_retries: int = Field(default=1, ge=0, le=3)


class PeriodComparisonRequest(BaseModel):
    company: str
    metric: str = "Revenue"
    periods: Optional[list[str]] = None
    period_scope: Optional[str] = None


class CompanyComparisonRequest(BaseModel):
    companies: list[str] = Field(min_length=2)
    metrics: list[str] = Field(default_factory=lambda: ["Revenue", "Net Income"])
    fiscal_year: Optional[int] = None
    fiscal_period: Optional[str] = None
    period_scope: Optional[str] = None