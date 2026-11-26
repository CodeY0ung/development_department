import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, ConsoleDetail, StageDetail } from "../api";

const STAGE_LABEL: Record<string, string> = {
  classify: "1. 분류",
  extract: "2. 추출",
  score: "3. 점수 (항목 판정)",
  link_answer: "4. 연결·답변",
};

function Json({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span className="muted">없음</span>;
  return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}

function StageCard({ s }: { s: StageDetail }) {
  return (
    <article className={`stage-card stage-${s.status}`} aria-labelledby={`st-${s.stage}`}>
      <header className="stage-card-head">
        <h3 id={`st-${s.stage}`}>{STAGE_LABEL[s.stage] ?? s.stage}</h3>
        <span className={`status status-${s.status === "done" ? "done" : s.status === "failed" ? "failed" : "processing"}`}>
          {s.status}
        </span>
      </header>
      <dl className="kv">
        <dt>앞 단계에서 받은 값</dt>
        <dd><Json value={s.upstream} /></dd>
        <dt>출력</dt>
        <dd><Json value={s.output} /></dd>
        <dt>토큰 (입력 / 출력 / 캐시 읽기)</dt>
        <dd className="num">{s.in_tok} / {s.out_tok} / {s.cache_read_tok}</dd>
        <dt>시간</dt>
        <dd className="num">{(s.latency_ms / 1000).toFixed(2)}초</dd>
        <dt>프롬프트</dt>
        <dd><code>{s.prompt_version ?? "-"}</code></dd>
        {s.error ? (
          <>
            <dt>오류</dt>
            <dd className="error">{s.error}</dd>
          </>
        ) : null}
      </dl>
      {s.tool_calls.length > 0 ? (
        <details>
          <summary>도구 호출 {s.tool_calls.length}건</summary>
          <ol className="tools">
            {s.tool_calls.map((t) => (
              <li key={t.seq}>
                <code>{t.name}</code>
                <Json value={t.args} />
                <Json value={t.result} />
              </li>
            ))}
          </ol>
        </details>
      ) : null}
    </article>
  );
}

export default function ConsoleDetailPage() {
  const { id = "" } = useParams();
  const [d, setD] = useState<ConsoleDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setD(await api.consoleDetail(id));
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "문의를 불러오지 못했습니다.");
    }
  }

  useEffect(() => {
    load();
    // 처리 중이면 자동으로 다시 불러온다
    const timer = window.setInterval(() => {
      if (d && (d.status === "queued" || d.status === "processing")) load();
    }, 2500);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, d?.status]);

  async function resolve() {
    setBusy(true);
    try {
      setD(await api.consoleResolve(id));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "처리하지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  if (error) {
    return (
      <div className="stack-xl">
        <section className="card">
          <p className="error" role="alert">{error}</p>
          <p><Link to="/console">콘솔 목록으로</Link></p>
        </section>
      </div>
    );
  }
  if (!d) {
    return <div className="stack-xl"><section className="card" aria-busy="true"><p className="muted">불러오는 중…</p></section></div>;
  }

  const openEsc = d.escalations.some((e) => e.resolved_at === null);
  const order = ["classify", "extract", "score", "link_answer"];
  const stages = [...d.stages].sort((a, b) => order.indexOf(a.stage) - order.indexOf(b.stage));

  return (
    <div className="stack-xl">
      <p><Link to="/console">콘솔 목록</Link></p>

      <section className="card result-head">
        <div>
          <p className="muted small">접수 <code>{d.public_id.slice(0, 8)}</code><span className="meta-sep" aria-hidden="true" />{d.source === "manual" ? "직접 입력" : d.source === "github" ? "GitHub 이슈" : "저장된 샘플"}</p>
          <h1 className="page-title">{d.title || "제목 없는 문의"}</h1>
          {d.source_url ? (
            <p className="muted small"><a href={d.source_url} target="_blank" rel="noopener noreferrer">원문 보기</a></p>
          ) : null}
        </div>
        <div className="head-actions">
          <span className={`status status-${d.status}`}>{d.status}</span>
          {openEsc ? (
            <button type="button" className="btn btn-primary" onClick={resolve} disabled={busy}>
              팀 확인 완료로 표시
            </button>
          ) : null}
        </div>
      </section>

      <section className="card" aria-labelledby="body-title">
        <h2 id="body-title" className="card-title">문의 원문</h2>
        <pre className="body-text">{d.body}</pre>
      </section>

      <section className="card" aria-labelledby="flow-title">
        <h2 id="flow-title" className="card-title">처리 단계 (체이닝)</h2>
        <p className="muted small">
          분류, 추출, 점수, 연결·답변 순서로 처리합니다. 각 단계의 "앞 단계에서 받은 값"이 다음 단계의 입력입니다.
          {d.run ? ` 실행: ${d.run.pipeline_version}, 상태 ${d.run.status}.` : ""}
        </p>
        {d.run?.error ? <p className="error">실행 오류: {d.run.error}</p> : null}
        <div className="stage-grid">
          {stages.map((s) => <StageCard key={s.stage} s={s} />)}
        </div>
      </section>

      <section className="card" aria-labelledby="out-title">
        <h2 id="out-title" className="card-title">문의자에게 보인 내용</h2>
        <p className="muted small">의견 {d.feedback === "helpful" ? "도움됨" : d.feedback === "not_helpful" ? "도움 안 됨" : "아직 없음"}<span className="meta-sep" aria-hidden="true" />팀 전달 {d.escalations.length}회</p>
        {d.notice ? <p className="notice" role="status">{d.notice}</p> : null}
        {d.answer ? <div className="answer-body">{d.answer}</div> : <p className="muted">답변이 없습니다.</p>}
        {d.missing_questions.length > 0 ? (
          <>
            <h3>보충 질문</h3>
            <ul className="list">{d.missing_questions.map((q) => <li key={q}>{q}</li>)}</ul>
          </>
        ) : null}
        {d.cited_issues.length > 0 ? (
          <>
            <h3>인용한 이슈</h3>
            <ul className="list links">
              {d.cited_issues.map((c) => (
                <li key={c.number}>
                  <a href={c.url} target="_blank" rel="noopener noreferrer">#{c.number}</a> <span className="muted">{c.title}</span>
                </li>
              ))}
            </ul>
          </>
        ) : null}
      </section>
    </div>
  );
}
