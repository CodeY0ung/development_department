"""FastAPI 서버. 실행: python -m uvicorn service.app:app --host 127.0.0.1 --port 8001"""
import logging
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from llm_config import get_client
from service import auth, config, inquiry_service, pipeline, results, results_ladder, results_rules, results_v0, store
from service.api.inquiries import router as inquiries_router
from service.api.auth import router as auth_router
from service.api.board import router as board_router
from service import board_sync
from service.tasks import run_task

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        store.init_db()
        inquiry_service.recover_interrupted()
        board_sync.seed_golden()
    except Exception:  # noqa: BLE001  (DB가 꺼져 있어도 평가 화면은 열어야 한다)
        log.exception("DB 준비 실패: 마이그레이션(alembic upgrade head)과 DATABASE_URL을 확인하세요")
    yield


app = FastAPI(title="VS Code 이슈 트리아지", lifespan=lifespan)
app.include_router(inquiries_router)
app.include_router(auth_router)
app.include_router(board_router)
client = get_client()
STATIC = Path(__file__).parent / "static"


class IssueRequest(BaseModel):
    issue: str
    mode: str = "separate"
    link: bool = True


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/results")
def results_page(_=Depends(auth.require("fde"))) -> FileResponse:
    return FileResponse(STATIC / "results.html")


@app.get("/results/ladder")
def results_ladder_page(_=Depends(auth.require("fde"))) -> FileResponse:
    return FileResponse(STATIC / "results_ladder.html")


@app.get("/api/results/rules")
def results_rules_data(run: str | None = None, _=Depends(auth.require("fde"))) -> dict:
    out = results_rules.build(run)
    if out is None:
        raise HTTPException(status_code=404, detail="평가 결과가 없습니다.")
    return out


@app.get("/api/results/versions")
def results_versions(_=Depends(auth.require("fde"))) -> dict:
    return {"items": results_ladder.versions(), "default": results_ladder.DEFAULT}


@app.get("/api/results/changes")
def results_changes(_=Depends(auth.require("fde"))) -> dict:
    return results_ladder.changes()


@app.get("/api/results/ladder")
def results_ladder_data(version: str = results_ladder.DEFAULT, _=Depends(auth.require("fde"))) -> dict:
    return results_ladder.build(version)


@app.get("/results/v0")
def results_v0_page(_=Depends(auth.require("fde"))) -> FileResponse:
    return FileResponse(STATIC / "results_v0.html")


@app.get("/api/results/v0")
def results_v0_data(_=Depends(auth.require("fde"))) -> dict:
    return results_v0.build()


@app.get("/api/results")
def results_data(_=Depends(auth.require("fde"))) -> dict:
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
