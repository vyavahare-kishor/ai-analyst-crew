from routers import analysis
from fastapi import FastAPI
from dotenv import load_dotenv
load_dotenv()


app = FastAPI(
    title="AI Analyst Crew",
    description="Multi-agent competitive analysis powered by CrewAI"
)

app.include_router(analysis.router)


@app.get("/")
def root():
    return {"name": "AI Analyst Crew", "status": "running", "docs": "/docs"}
