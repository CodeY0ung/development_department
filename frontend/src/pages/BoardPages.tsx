import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, BoardDetail, BoardItem, EvalRow, MyInquiry } from "../api";
import { hasRole, useAuth } from "../auth/AuthContext";
import { NeedLogin } from "./AuthPages";

const STATUS_LABEL: Record<string, string> = { queued: "대기", processing: "처리 중", done: "답변 완료", failed: "실패" };
const TASK_LABEL: Record<string, string> = { classify: "분류", extract: "추출", score: "점수" };
const VERSION_LABEL: Record<string, string> = { v0: "v0 기준", v0repeat: "v0 재실행", v1: "v1 체이닝" };

function when(iso: string | null) {
  return iso ? new Date(iso).toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }) : "-";
}

export function BoardPage() {
  const [items, setItems] = useState<BoardItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "ask" | "eval">("all");

  useEffect(() => {
    api.board().then((r) => setItems(r.items)).catch((e) => setError(e instanceof ApiError ? e.message : "게시판을 불러오지 못했습니다."));
  }, []);

  const shown = (items ?? []).filter((i) => (filter === "all" ? true : filter === "eval" ? i.eval : !i.eval));

  return (
    <div className="stack-xl">
      <section className="console-head">
        <div>
          <h1 className="page-title">다른 사람들의 문의</h1>
          <p className="muted small">공개된 문의와 자동 답변을 볼 수 있습니다. 골든셋 글은 평가 데이터로 표시됩니다.</p>
        </div>
        <div className="segmented" role="group" aria-label="게시판 필터">
          {(["all", "ask", "eval"] as const).map((f) => (
            <button key={f} type="button" className="seg" aria-pressed={filter === f} onClick={() => setFilter(f)}>
              {f === "all" ? "전체" : f === "ask" ? "문의" : "평가 데이터"}
            </button>
          ))}
        </div>
      </section>

      {error ? <p className="error" role="alert">{error}</p> : null}
      {items === null && !error ? <p className="muted">불러오는 중…</p> : null}

      <section className="board-list" aria-label="글 목록">
        {shown.map((i) => (
          <Link key={i.public_id} to={`/board/${i.public_id}`} className="board-row">
            <div className="board-main">
              <div className="board-title">
                
                <span>{i.title}</span>
              </div>
              {i.answer_preview ? <p className="board-preview">{i.answer_preview}</p> : null}
            </div>
            <div className="board-meta">
              {i.board_label ? <span className="chip chip-label">{i.board_label}</span> : <span className="muted small">라벨 없음</span>}
              {i.eval ? <span className="pill pill-eval">평가 데이터</span> : <span className={`status status-${i.status}`}>{STATUS_LABEL[i.status] ?? i.status}</span>}
              <span className="muted small">{i.author}<span className="meta-sep" aria-hidden="true" />{when(i.created_at)}</span>
            </div>
          </Link>
        ))}
        {items && shown.length === 0 ? <p className="muted">표시할 글이 없습니다.</p> : null}
      </section>
    </div>
  );
}

function EvalTable({ rows }: { rows: EvalRow[] }) {
  const versions = [...new Set(rows.map((r) => r.version))];
  const tasks = ["classify", "extract", "score"].filter((t) => rows.some((r) => r.task === t));
  if (versions.length === 0) return <p className="muted">아직 평가 결과가 없습니다.</p>;
  return (
    <div className="scroll">
      <table className="table">
        <thead>
          <tr>
            <th className="l">버전</th>
            {tasks.map((t) => <th key={t} className="l">{TASK_LABEL[t]}</th>)}
          </tr>
        </thead>
        <tbody>
          {versions.map((v) => (
            <tr key={v}>
              <td className="l">{VERSION_LABEL[v] ?? v}</td>
              {tasks.map((t) => {
                const r = rows.find((x) => x.version === v && x.task === t);
                if (!r) return <td key={t} className="l">-</td>;
                const val = typeof r.pred === "object" && r.pred && "value" in (r.pred as object) ? (r.pred as { value: unknown }).value : r.pred;
                const text = typeof val === "object" && val !== null ? JSON.stringify(val) : String(val ?? "-");
                return (
                  <td key={t} className="l">
                    <span className={r.correct ? "ok-mark" : "bad-mark"}>{r.correct ? "맞음" : "틀림"}</span>
                    <span className="muted small"> {text}</span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function BoardDetailPage() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const [d, setD] = useState<BoardDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.boardDetail(id).then(setD).catch((e) => setError(e instanceof ApiError ? e.message : "글을 불러오지 못했습니다."));
  }, [id]);

  if (error) return <section className="card"><p className="error" role="alert">{error}</p><p><Link to="/board">게시판으로</Link></p></section>;
  if (!d) return <section className="card" aria-busy="true"><p className="muted">불러오는 중…</p></section>;

  return (
    <div className="stack-xl">
      <p><Link to="/board">게시판</Link></p>
      <section className="card">
        <div className="board-title">
          {d.source === "golden" ? <span className="pill pill-eval">평가 데이터</span> : null}
          {d.board_label ? <span className="chip chip-label">{d.board_label}</span> : null}
        </div>
        <h1 className="page-title">{d.title}</h1>
        <p className="muted small">
          {d.author}
          {d.source_url ? <><span className="meta-sep" aria-hidden="true" /><a href={d.source_url} target="_blank" rel="noopener noreferrer">원문</a></> : null}
        </p>
        <h2 className="card-title">질문</h2>
        <pre className="body-text">{d.body}</pre>
      </section>

      <section className="card">
        <h2 className="card-title">자동 답변</h2>
        {d.answer ? <div className="answer-body">{d.answer}</div> : <p className="muted">답변이 없습니다.</p>}
        {d.missing_questions.length > 0 ? (
          <>
            <h3>보충 질문</h3>
            <ul className="list">{d.missing_questions.map((q) => <li key={q}>{q}</li>)}</ul>
          </>
        ) : null}
      </section>

      {d.source === "golden" && hasRole(user, "fde") ? (
        <section className="card">
          <h2 className="card-title">평가 결과 (FDE)</h2>
          <p className="muted small">정답 라벨 {d.eval_reference?.cls ?? "-"}. 평가를 다시 돌리면 이 표가 자동으로 갱신됩니다.</p>
          <EvalTable rows={d.eval_results} />
        </section>
      ) : null}
    </div>
  );
}

export function MyPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<MyInquiry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!user) return;
    api.myInquiries().then((r) => setItems(r.items)).catch((e) => setError(e instanceof ApiError ? e.message : "목록을 불러오지 못했습니다."));
  }, [user]);

  return (
    <NeedLogin>
      <div className="stack-xl">
        <section className="console-head">
          <div>
            <h1 className="page-title">보낸 문의</h1>
          </div>
          <Link className="btn btn-primary" to="/">새 문의</Link>
        </section>
        {error ? <p className="error" role="alert">{error}</p> : null}
        <section className="card">
          {items === null && !error ? <p className="muted">불러오는 중…</p> : null}
          {items && items.length === 0 ? <p className="muted">아직 보낸 문의가 없습니다.</p> : null}
          <ul className="list links">
            {(items ?? []).map((i) => (
              <li key={i.public_id}>
                <Link to={`/inquiries/${i.public_id}`}>{i.title}</Link>{" "}
                <span className={`status status-${i.status}`}>{STATUS_LABEL[i.status] ?? i.status}</span>{" "}
                <span className="muted small">
                  {i.visibility === "public" ? "게시판 공개" : i.visibility === "hidden" ? "팀이 숨김" : "비공개"}<span className="meta-sep" aria-hidden="true" />{when(i.created_at)}
                </span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </NeedLogin>
  );
}
