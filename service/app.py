"""FastAPI 서버. 실행: python -m uvicorn service.app:app --host 127.0.0.1 --port 8001"""
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from llm_config import get_client
from service import config, pipeline, results, store
from service.tasks import run_task

app = FastAPI(title="VS Code 이슈 트리아지")
client = get_client()
store.init_db()
STATIC = Path(__file__).parent / "static"


class IssueRequest(BaseModel):
    issue: str
    mode: str = "separate"
    link: bool = True


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/results")
def results_page() -> FileResponse:
    return FileResponse(STATIC / "results.html")


@app.get("/api/results")
def results_data() -> dict:
    return results.build()


@app.get("/api/config")
def get_config() -> dict:
    return config.load()


@app.get("/api/issues")
def issues() -> dict:
    return {"issues": store.list_issues()}


@app.get("/api/history")
def history() -> dict:
    return {"history": store.list_history()}


@app.post("/api/triage")
def triage(req: IssueRequest) -> dict:
    if not req.issue.strip():
        raise HTTPException(status_code=400, detail="issue가 비었습니다.")
    try:
        st = pipeline.run_pipeline(req.issue, req.mode, req.link, client, save=True)
    except Exception as e:  # noqa: BLE001
        return JSONResponse(status_code=500, content={"error": f"{type(e).__name__}: {e}"})
    return asdict(st)


@app.post("/api/task/{task}")
def one_task(task: str, req: IssueRequest) -> dict:
    if task not in ("classify", "score", "extract"):
        raise HTTPException(status_code=404, detail=f"unknown task: {task}")
    r = run_task(config.spec_for(task), req.issue, client)
    return asdict(r)
