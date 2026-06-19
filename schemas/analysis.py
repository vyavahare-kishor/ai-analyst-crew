from pydantic import BaseModel
from typing import Optional


class AnalysisRequest(BaseModel):
    company: str
    # e.g. "pricing strategy", "AI product roadmap"
    focus: Optional[str] = None


class AnalysisResponse(BaseModel):
    company: str
    research_notes: str
    analysis: str
    final_report: str
