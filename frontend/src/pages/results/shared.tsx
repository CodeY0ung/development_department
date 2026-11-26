import { useEffect, useState, type ReactNode } from "react";
import "./results.css";

/* 평가 결과 화면 공용 부분: 데이터 불러오기, 표시 형식, 혼동 행렬, 칸 하나. */

export function useJson<T>(url: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json() as Promise<T>;
      })
      .then((d) => alive && setData(d))
      .catch((e: unknown) => alive && setError(`결과를 불러오지 못했습니다. ${e instanceof Error ? e.message : ""}`.trim()));
    return () => {
      alive = false;
    };
  }, [url]);
  return { data, error };
}

export const pct = (v: number | null | undefined) => (v == null ? "–" : `${(v * 100).toFixed(1)}%`);
export const num = (v: number | null | undefined, d = 3) => (v == null ? "–" : v.toFixed(d));
export const usd = (v: number) => `$${v.toFixed(3)}`;
export const sec = (v: number) => `${v.toFixed(1)}초`;
export const f3 = (v: number | null | undefined) => (v == null ? "-" : Number(v).toFixed(3));
export const sgn = (v: number | null | undefined) => (v == null ? "-" : `${v >= 0 ? "+" : ""}${Number(v).toFixed(3)}`);
export const won = (v: number) => Math.round(v).toLocaleString("ko-KR");

export function Tile({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) {
  return (
    <div className="kpi">
      <span className="kpi-k">{label}</span>
      <span className="kpi-v">{value}</span>
      {sub ? <span className="kpi-k">{sub}</span> : null}
    </div>
  );
}

/* 혼동 행렬 (cells 형식: 버전 비교와 v0 화면). 대각선은 맞힌 것, 나머지는 틀린 것. */
export interface CellMatrix {
  name: string;
  rows: string[];
  cols: string[];
  cells: number[][];
  per_class?: { label: string; gold: number; pred: number; precision: number; recall: number; f1: number }[];
}

export function CellMatrixView({ m, tone }: { m: CellMatrix; tone?: string }) {
  return (
    <div className="res-block">
      <h3 className="res-h3">{tone ? `${tone} ` : ""}혼동 행렬: {m.name}</h3>
      <p className="muted small">행은 정답, 열은 모델 예측입니다. 파란 칸이 맞힌 것, 주황 칸이 틀린 것입니다.</p>
      <div className="scroll">
        <table className="res-cm">
          <thead>
            <tr>
              <th className="l">정답 ＼ 예측</th>
              {m.cols.map((c) => <th key={c}>{c}</th>)}
              <th>합계</th>
            </tr>
          </thead>
          <tbody>
            {m.rows.map((r, i) => {
              const total = m.cells[i].reduce((a, b) => a + b, 0);
              return (
                <tr key={r}>
                  <th className="l">{r}</th>
                  {m.cells[i].map((v, j) => {
                    const same = m.cols[j] === r;
                    const a = total ? v / total : 0;
                    const bg = v ? `color-mix(in srgb, var(--${same ? "accent" : "warn"}) ${Math.round(12 + a * 60)}%, var(--surface))` : undefined;
                    return (
                      <td key={j} style={{ background: bg }}>
                        {v}
                      </td>
                    );
                  })}
                  <td>{total}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {m.per_class ? (
        <>
          <h3 className="res-h3">클래스별 지표</h3>
          <div className="scroll">
            <table className="table">
              <thead>
                <tr>
                  <th className="l">클래스</th>
                  <th>정답 수</th>
                  <th>예측 수</th>
                  <th>정밀도</th>
                  <th>재현율</th>
                  <th>F1</th>
                </tr>
              </thead>
              <tbody>
                {m.per_class.map((c) => (
                  <tr key={c.label}>
                    <td className="l">{c.label}</td>
                    <td>{c.gold}</td>
                    <td>{c.pred}</td>
                    <td>{pct(c.precision)}</td>
                    <td>{pct(c.recall)}</td>
                    <td>{num(c.f1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
    </div>
  );
}

/* 혼동 행렬 (counts 형식: 평가 결과 화면). 행의 재현율을 오른쪽에 붙인다. */
export interface CountMatrix {
  name: string;
  rows: string[];
  cols: string[];
  counts: number[][];
}

export function CountMatrixView({ m }: { m: CountMatrix }) {
  const tot = m.counts.map((r) => r.reduce((a, b) => a + b, 0));
  let worst: { n: number; g: string; p: string } | null = null;
  m.counts.forEach((row, i) =>
    row.forEach((n, j) => {
      if (m.rows[i] !== m.cols[j] && n > 0 && (!worst || n > worst.n)) worst = { n, g: m.rows[i], p: m.cols[j] };
    }),
  );
  return (
    <div className="res-block">
      <p className="muted small">
        <b className="fg">{m.name}</b> {worst ? `· 가장 많이 틀린 쌍: ${(worst as { g: string }).g} → ${(worst as { p: string }).p} ${(worst as { n: number }).n}건` : "· 틀린 건 없음"}
      </p>
      <div className="scroll">
        <table className="res-cm">
          <thead>
            <tr>
              <th className="l">정답</th>
              {m.cols.map((c) => <th key={c}>{c}</th>)}
              <th>재현율</th>
            </tr>
          </thead>
          <tbody>
            {m.counts.map((row, i) => {
              const t = tot[i];
              const k = m.cols.indexOf(m.rows[i]);
              return (
                <tr key={m.rows[i]}>
                  <th className="l">
                    {m.rows[i]} <span className="muted">({t})</span>
                  </th>
                  {row.map((n, j) => {
                    const frac = t ? n / t : 0;
                    const diag = m.rows[i] === m.cols[j];
                    const bg = n ? `color-mix(in srgb, var(--accent) ${Math.round(8 + frac * 80)}%, var(--surface))` : undefined;
                    return (
                      <td key={j} className={`${diag ? "diag" : ""} ${n ? "" : "zero"}`} style={{ background: bg }}>
                        {n || "·"}
                      </td>
                    );
                  })}
                  <td className="muted">{t && k >= 0 ? (row[k] / t).toFixed(2) : "-"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
