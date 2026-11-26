import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, ConsoleItem, Notification } from "../api";

const STATUS_LABEL: Record<string, string> = {
  queued: "대기",
  processing: "처리 중",
  done: "답변 완료",
  failed: "실패",
};

function when(iso: string | null) {
  return iso ? new Date(iso).toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }) : "-";
}

export default function ConsolePage() {
  const [items, setItems] = useState<ConsoleItem[] | null>(null);
  const [notes, setNotes] = useState<Notification[]>([]);
  const [openEsc, setOpenEsc] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "escalated" | "failed">("all");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [list, n] = await Promise.all([api.consoleList(), api.notifications()]);
        if (cancelled) return;
        setItems(list.items);
        setNotes(n.items);
        setOpenEsc(n.open_escalations);
        setError(null);
      } catch (e) {
        if (!cancelled) setError(e instanceof ApiError ? e.message : "목록을 불러오지 못했습니다.");
      }
    }
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  const shown = (items ?? []).filter((i) =>
    filter === "all" ? true : filter === "escalated" ? i.escalated : i.status === "failed",
  );

  return (
    <div className="stack-xl">
      <section className="console-head">
        <div>
          <h1 className="page-title">문의 현황</h1>
          <p className="muted small">문의자에게는 보이지 않는 분류, 단계 기록, 도구 호출을 여기서 봅니다. 15초마다 갱신합니다.</p>
        </div>
        <div className="kpis" role="list">
          <div className="kpi" role="listitem">
            <span className="kpi-v">{items?.length ?? "–"}</span>
            <span className="kpi-k">전체</span>
          </div>
          <div className="kpi kpi-warn" role="listitem">
            <span className="kpi-v">{openEsc}</span>
            <span className="kpi-k">팀 전달 대기</span>
          </div>
        </div>
      </section>

      {error ? <p className="error" role="alert">{error}</p> : null}

      <section className="card" aria-labelledby="notes-title">
        <h2 id="notes-title" className="card-title">알림</h2>
        {notes.length === 0 ? (
          <p className="muted small">새 알림이 없습니다.</p>
        ) : (
          <ul className="notes">
            {notes.slice(0, 12).map((n) => (
              <li key={`${n.kind}-${n.public_id}-${n.at}`}>
                <span className={`pill pill-${n.kind}`}>{n.kind === "escalated" ? "팀 전달" : "새 문의"}</span>
                <Link to={`/console/inquiries/${n.public_id}`}>{n.title}</Link>
                <span className="muted small">{when(n.at)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card" aria-labelledby="list-title">
        <div className="list-head">
          <h2 id="list-title" className="card-title">최근 문의</h2>
          <div className="segmented" role="group" aria-label="목록 필터">
            {(["all", "escalated", "failed"] as const).map((f) => (
              <button
                key={f}
                type="button"
                className="seg"
                aria-pressed={filter === f}
                onClick={() => setFilter(f)}
              >
                {f === "all" ? "전체" : f === "escalated" ? "팀 전달" : "실패"}
              </button>
            ))}
          </div>
        </div>

        {items === null ? (
          <p className="muted">불러오는 중…</p>
        ) : shown.length === 0 ? (
          <p className="muted">해당하는 문의가 없습니다.</p>
        ) : (
          <div className="scroll">
            <table className="table">
              <thead>
                <tr>
                  <th className="l">제목</th>
                  <th className="l">상태</th>
                  <th className="l">분류</th>
                  <th className="l">전달</th>
                  <th className="l">의견</th>
                  <th className="l">접수</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((i) => (
                  <tr key={i.public_id}>
                    <td className="l wrap">
                      <Link to={`/console/inquiries/${i.public_id}`}>{i.title}</Link>
                      {i.source !== "manual" ? <span className="chip">{i.source === "github" ? "GitHub" : "샘플"}</span> : null}
                    </td>
                    <td className="l">
                      <span className={`status status-${i.status}`}>{STATUS_LABEL[i.status] ?? i.status}</span>
                    </td>
                    <td className="l">{i.classify ?? "-"}</td>
                    <td className="l">{i.escalated ? <span className="pill pill-escalated">대기</span> : "-"}</td>
                    <td className="l">{i.feedback === "helpful" ? "도움됨" : i.feedback === "not_helpful" ? "안 됨" : "-"}</td>
                    <td className="l">{when(i.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
