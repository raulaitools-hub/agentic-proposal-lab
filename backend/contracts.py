"""Contratos de datos para planificación e investigación."""
from pydantic import BaseModel, Field

class Analysis(BaseModel):
    requirements: list[str] = Field(min_length=1, max_length=12)
    assumptions: list[str] = Field(default_factory=list, max_length=10)
    questions: list[str] = Field(default_factory=list, max_length=10)

class SearchPlan(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=3)

class ReviewResult(BaseModel):
    issues: list[str] = Field(default_factory=list, max_length=10)
    needs_revision: bool
