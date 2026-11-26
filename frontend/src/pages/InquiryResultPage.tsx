import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, InquiryView, StageName, StageStatus } from "../api";

const STAGE_LABEL: Record<StageName, string> = {
  classify: "분류",
  extract: "증상·환경 추출",
  score: "정보 완성도 점수",
  link_answer: "비슷한 이슈 연결과 답변",
};

const STATUS_LABEL: Record<StageStatus, string> = {
  pending: "대기",
  running: "진행 중",
  done: "완료",
  failed: "실패",
  skipped: "건너뜀",
};

const POLL_MS = 2000;

export default function InquiryResultPage() {
  const { publicId = "" } = useParams();
  const [view, setView] = useState<InquiryView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    let timer: number | undefined;
    let cancelled = false;

    async function load() {
      try {
        const v = await api.getInquiry(publicId);
        if (cancelled) return;
        setView(v);
        setError(null);
        if (v.status === "queued" || v.status === "processing") {
          timer = window.setTimeout(load, POLL_MS);
        }
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof ApiError ? e.message : "문의를 불러오지 못했습니다.");
      }
    }

    load();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [publicId]);

  async function escalate() {
    setActionError(null);
    setActing(true);
    try {
      setView(await api.escalate(publicId));
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "팀에 전달하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setActing(false);
    }
  }

  async function sendFeedback(helpful: boolean) {
    setActionError(null);
    setActing(true);
    try {
      setView(await api.feedback(publicId, helpful));
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "의견을 저장하지 못했습니다.");
    } finally {
      setActing(false);
    }
  }

  if (error) {
    return (
      <div className="stack-xl">
        <section className="card">
          <h1 className="page-title">문의를 불러오지 못했습니다</h1>
          <p className="error" role="alert">{error}</p>
          <p><Link to="/">새 문의 작성으로 돌아가기</Link></p>
        </section>
      </div>
    );
  }

  if (!view) {
    return (
      <div className="stack-xl">
        <section className="card" aria-busy="true">
          <p className="muted">문의를 불러오는 중…</p>
        </section>
      </div>
    );
  }

  const processing = view.status === "queued" || view.status === "processing";

  return (
    <div className="stack-xl">
      <section className="card result-head">
        <div>
          <p className="muted small">접수 번호 <code>{view.public_id.slice(0, 8)}</code></p>
          <h1 className="page-title">{view.title || "제목 없는 문의"}</h1>
          {view.source === "github" && view.source_url ? (
            <p className="muted small">
              GitHub 이슈 #{view.source_number}<span className="meta-sep" aria-hidden="true" />
              <a href={view.source_url} target="_blank" rel="noopener noreferrer">원문 보기</a>
            </p>
          ) : null}
        </div>
        <span className={`status status-${view.status}`}>
          {view.status === "done" ? "답변 완료" : view.status === "failed" ? "처리 실패" : "처리 중"}
        </span>
      </section>

      <section className="card" aria-labelledby="stages-title">
        <h2 id="stages-title" className="card-title">처리 단계</h2>
        <ol className="stages">
          {view.stages.map((s) => (
            <li key={s.stage} className={`stage stage-${s.status}`}>
              <span className="stage-dot" aria-hidden="true" />
              <span className="stage-name">{STAGE_LABEL[s.stage]}</span>
              <span className="stage-status">{STATUS_LABEL[s.status]}</span>
            </li>
          ))}
        </ol>
        {processing ? <p className="muted small">결과를 기다리는 중입니다. 자동으로 갱신됩니다.</p> : null}
      </section>

      {view.notice ? <p className="notice" role="status">{view.notice}</p> : null}

      {view.answer ? (
        <section className="card answer" aria-labelledby="answer-title">
          <div className="answer-head">
            <h2 id="answer-title" className="card-title">답변 초안</h2>
            <span className="chip">자동 생성</span>
          </div>
          <div className="answer-body">{view.answer}</div>
        </section>
      ) : null}

      {view.answer ? (
        <section className="card actions-card" aria-labelledby="next-title">
          <h2 id="next-title" className="card-title">답변이 도움이 되셨나요?</h2>
          {view.escalated ? (
            <p className="notice" role="status">
              팀에 전달했습니다. 담당자가 확인한 뒤 이 화면에 답을 올려 드립니다.
            </p>
          ) : (
            <>
              <p className="muted small">자동 답변이 맞지 않거나 사람이 봐야 하면 팀에 전달해 주세요.</p>
              <div className="action-row">
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => sendFeedback(true)}
                  disabled={acting || view.feedback !== null}
                  aria-pressed={view.feedback === "helpful"}
                >
                  도움이 됐어요
                </button>
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => sendFeedback(false)}
                  disabled={acting || view.feedback !== null}
                  aria-pressed={view.feedback === "not_helpful"}
                >
                  도움이 안 됐어요
                </button>
                <button type="button" className="btn btn-primary" onClick={escalate} disabled={acting}>
                  {acting ? <span className="spinner" aria-hidden="true" /> : null}
                  팀에 전달
                </button>
              </div>
              {view.feedback ? <p className="muted small">의견을 남겨 주셔서 감사합니다.</p> : null}
            </>
          )}
          {actionError ? (
            <p className="error" role="alert">{actionError}</p>
          ) : null}
        </section>
      ) : null}

      {view.missing_questions.length > 0 ? (
        <section className="card" aria-labelledby="ask-title">
          <h2 id="ask-title" className="card-title">함께 알려 주시면 좋은 내용</h2>
          <ul className="list">
            {view.missing_questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </section>
      ) : null}

      {view.cited_issues.length > 0 ? (
        <section className="card" aria-labelledby="cited-title">
          <h2 id="cited-title" className="card-title">비슷한 이슈</h2>
          <ul className="list links">
            {view.cited_issues.map((c) => (
              <li key={c.number}>
                <a href={c.url} target="_blank" rel="noopener noreferrer">#{c.number}</a>
                <span className="muted"> {c.title}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <p><Link to="/">새 문의 작성</Link></p>
    </div>
  );
}
