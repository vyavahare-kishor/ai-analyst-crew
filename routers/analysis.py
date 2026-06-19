from fastapi.responses import StreamingResponse
import json
from services.crew import run_analysis, run_analysis_streaming
from fastapi import APIRouter, HTTPException
from schemas.analysis import AnalysisRequest, AnalysisResponse
from services.crew import run_analysis

router = APIRouter(prefix="/analysis", tags=["Analyst Crew"])


@router.post("/", response_model=AnalysisResponse)
def analyse_company(request: AnalysisRequest):
    """
    Runs a 3-agent crew (Researcher -> Analyst -> Writer) to produce
    a competitive analysis report on any company.
    """
    try:
        result = run_analysis(request.company, request.focus)
        return AnalysisResponse(
            company=request.company,
            research_notes=result["research_notes"],
            analysis=result["analysis"],
            final_report=result["final_report"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
def analyse_company_stream(request: AnalysisRequest):
    def generate():
        for event in run_analysis_streaming(request.company, request.focus):
            yield f"data: {json.dumps(event)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
