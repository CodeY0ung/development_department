"""LLM 태스크 3종을 호출하는 FastAPI 서버. 브라우저 클라이언트는 index.html.

실행: uvicorn app:app --reload  → http://127.0.0.1:8000
"""
import random
from pathlib import Path

import anthropic
from llm_config import get_client
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

import llm_cls
import llm_extract
import llm_scoring


from eval_api import router as eval_router  # 평가 결과 화면과 API

app = FastAPI()
app.include_router(eval_router)
client = get_client()

TASKS = {
    "cls": (llm_cls.classify, llm_cls.SAMPLE_INQUIRIES),
    "scoring": (llm_scoring.score, llm_scoring.SAMPLE_INQUIRIES),
    "extract": (llm_extract.extract, llm_extract.SAMPLE_INQUIRIES),
}


class TaskRequest(BaseModel):
    inquiry: str | None = None  # 비우면 샘플 문의를 랜덤으로 사용


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "index.html")


@app.post("/api/{task}")
def run_task(task: str, req: TaskRequest) -> dict:
    if task not in TASKS:
        raise HTTPException(status_code=404, detail=f"unknown task: {task}")
    fn, samples = TASKS[task]
    inquiry = (req.inquiry or "").strip() or random.choice(samples)
    try:
        result = fn(client, inquiry)
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"task": task, "inquiry": inquiry, "error": f"{type(e).__name__}: {e}"},
        )
    return {"task": task, "inquiry": inquiry, "result": result}
