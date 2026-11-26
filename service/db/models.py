"""테이블 정의. 마이그레이션(Alembic)은 이 정의를 기준으로 만든다.

inquiries 1:N runs 1:N stage_results 1:N tool_calls
inquiries 1:1 inquiry_feedback, inquiries 1:N escalations
known_issues: 검색 대상 해결 이슈. 추후 RAG 임베딩 테이블을 여기에 연결한다.
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    nickname: Mapped[str] = mapped_column(String(40))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(20), default="user")  # user | team | fde | admin | system
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # 올리면 이전 토큰이 모두 무효
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EvalResult(Base):
    """골든셋 문항 하나에 대한 평가 실행 결과. 실행(버전)마다 한 줄씩 쌓는다."""
    __tablename__ = "eval_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inquiry_id: Mapped[int] = mapped_column(ForeignKey("inquiries.id", ondelete="CASCADE"), index=True)
    version: Mapped[str] = mapped_column(String(40))   # v0 | v0repeat | v1
    task: Mapped[str] = mapped_column(String(20))      # classify | extract | score
    pred: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    correct: Mapped[bool] = mapped_column(Boolean)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KnownIssue(Base):
    __tablename__ = "known_issues"
    number: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    labels: Mapped[list] = mapped_column(JSONB, default=list)
    state: Mapped[str] = mapped_column(String(20), default="closed")
    created: Mapped[str] = mapped_column(String(40), default="")


class Inquiry(Base):
    __tablename__ = "inquiries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(Text, default="")
    body: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20))            # manual | github | saved_sample | golden
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    visibility: Mapped[str] = mapped_column(String(10), default="public", server_default="public")  # public | private | hidden
    board_label: Mapped[str | None] = mapped_column(String(20), nullable=True)  # 게시판에 보이는 분류 라벨
    source_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | processing | done | failed
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    cited_issues: Mapped[list] = mapped_column(JSONB, default=list)
    missing_questions: Mapped[list] = mapped_column(JSONB, default=list)
    notice: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    runs = relationship("Run", back_populates="inquiry", order_by="Run.id")
    feedback = relationship("InquiryFeedback", back_populates="inquiry", uselist=False)
    escalations = relationship("Escalation", back_populates="inquiry", order_by="Escalation.id")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inquiry_id: Mapped[int] = mapped_column(ForeignKey("inquiries.id", ondelete="CASCADE"), index=True)
    pipeline_version: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued | running | done | failed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    inquiry = relationship("Inquiry", back_populates="runs")
    stages = relationship("StageResult", back_populates="run", order_by="StageResult.id")


class StageResult(Base):
    __tablename__ = "stage_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    stage: Mapped[str] = mapped_column(String(30))              # classify | extract | score | link_answer
    status: Mapped[str] = mapped_column(String(20))             # running | done | failed
    upstream: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # 앞 단계에서 넘겨받은 값
    output: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    prompt_sha: Mapped[str | None] = mapped_column(String(16), nullable=True)
    in_tok: Mapped[int] = mapped_column(Integer, default=0)
    out_tok: Mapped[int] = mapped_column(Integer, default=0)
    cache_read_tok: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run = relationship("Run", back_populates="stages")
    tool_calls = relationship("ToolCall", back_populates="stage", order_by="ToolCall.seq")


class ToolCall(Base):
    __tablename__ = "tool_calls"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stage_result_id: Mapped[int] = mapped_column(ForeignKey("stage_results.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(40))
    args: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    stage = relationship("StageResult", back_populates="tool_calls")


class InquiryFeedback(Base):
    __tablename__ = "inquiry_feedback"
    inquiry_id: Mapped[int] = mapped_column(ForeignKey("inquiries.id", ondelete="CASCADE"), primary_key=True)
    helpful: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    inquiry = relationship("Inquiry", back_populates="feedback")


class Escalation(Base):
    __tablename__ = "escalations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inquiry_id: Mapped[int] = mapped_column(ForeignKey("inquiries.id", ondelete="CASCADE"), index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    inquiry = relationship("Inquiry", back_populates="escalations")
