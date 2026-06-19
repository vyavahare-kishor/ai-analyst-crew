from crewai.tools import tool
from tavily import TavilyClient
from dotenv import load_dotenv
from pathlib import Path
import os

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


@tool("Web Search")
def web_search(query: str) -> str:
    """Search the web for current information. Use for company facts, news, market data."""
    response = tavily_client.search(query, max_results=3)
    results = response.get("results", [])

    if not results:
        return "No results found."

    formatted = [f"Source: {r['title']}\n{r['content']}" for r in results]
    return "\n\n---\n\n".join(formatted)
