import { useState } from "react";
import { CellMatrixView, Tile, pct, num, sec, useJson, usd, won, type CellMatrix } from "./shared";

/* v0 평가 결과 화면 (/results/v0). 데이터: /api/results/v0 */

type Scores = Record<string, number | null | undefined>;
interface V0Cost {
  in_tok: number;
  out_tok: number;
  cache_read_tok: number;
  cost_idx: number;
  usd_per_1k: number;
  calls: number;
  latency: number;
  latency_p50: number;
  latency_p95: number;
}
interface V0Error {
  field: string;
  gold: string;
  pred: string;
  n: number;
  examples: { idx: number; title: string; synthetic: boolean }[];
}
interface V0Task {
  id: "classify" | "score" | "extract";
  title: string;
  ready: boolean;
  system: string;
  metrics: Scores;
  metrics_real: Scores;
  n_real: number;
  primary_ci: number[];
  wrong: number;
  cost: V0Cost;
  matrices: CellMatrix[];
  errors: V0Error[];
  advice: {
    read: string;
    chains: { title: string; tag: string; steps: [string, string][] }[];
    skip: [string, string][];
  };
}
interface V0Data {
  model: string;
  n: number;
  config_id: string;
  tasks: V0Task[];
  error?: string;
}

const COLS: Record<V0Task["id"], [string, string, "pct" | "num" | "str"][]> = {
  classify: [
    ["acc", "정확도", "pct"],
    ["macro_f1", "macro-F1", "num"],
    ["parse_fail", "파싱 실패", "str"],
  ],
  score: [
    ["exact", "완전일치", "pct"],
    ["qwk", "QWK", "num"],
    ["mae", "MAE (낮을수록 좋음)", "num"],
    ["parse_fail", "파싱 실패", "str"],
  ],
  extract: [
    ["acc_os_and_symptom", "OS+증상 동시", "pct"],
    ["acc_os", "OS 정확도", "pct"],
    ["acc_symptom", "증상 정확도", "pct"],
    ["macro_f1_symptom", "증상 macro-F1", "num"],
    ["parse_fail", "파싱 실패", "str"],
  ],
};
const HEADLINE: Record<V0Task["id"], string> = {
  classify: "acc",
  score: "qwk",
  extract: "acc_os_and_symptom",
};

function fmtBy(kind: "pct" | "num" | "str", v: number | null | undefined) {
  if (v == null) return "–";
  if (kind === "pct") return pct(v);
  if (kind === "num") return num(v);
  return String(v);
}

function TaskPanel({ t, n }: { t: V0Task; n: number }) {
  if (!t.ready) return <section className="card"><p className="muted">저장된 v0 응답이 없습니다.</p></section>;
  const c = t.cost;
  return (
    <>
      <section className="card">
        <h2 className="card-title">{t.title} 평가지표 (200건)</h2>
        <h3 className="res-h3">정확도</h3>
        <div className="kpis">
          {COLS[t.id].map(([k, label, kind]) => (
            <Tile key={k} label={label} value={fmtBy(kind, t.metrics[k])} sub={`실제 데이터 ${t.n_real}건: ${fmtBy(kind, t.metrics_real[k])}`} />
          ))}
          <Tile label="오답" value={`${t.wrong} / ${n}`} sub={`맞힌 비율 95% 구간 ${pct(t.primary_ci[0])} ~ ${pct(t.primary_ci[1])}`} />
        </div>
        {t.id === "score" ? (
          <p className="res-note">v0는 항목을 나누지 않고 점수를 직접 매긴다. 그래서 항목별(env, steps, expected, timing, error) 판정 지표는 v0에 없다.</p>
        ) : null}

        <h3 className="res-h3">비용</h3>
        <div className="kpis">
          <Tile label="1,000건 비용 (정가 환산)" value={usd(c.usd_per_1k)} sub="캐시 할인 미적용" />
          <Tile label="비용지수" value={won(c.cost_idx)} sub="입력 + 5 × 출력 토큰" />
          <Tile label="입력 토큰 / 문항" value={won(c.in_tok)} sub={`이 중 캐시 읽기 ${won(c.cache_read_tok)}`} />
          <Tile label="출력 토큰 / 문항" value={won(c.out_tok)} sub={`문항당 호출 ${c.calls}번`} />
        </div>

        <h3 className="res-h3">속도</h3>
        <div className="kpis">
          <Tile label="응답 시간 p50" value={sec(c.latency_p50)} sub="문항의 절반이 이 시간 안" />
          <Tile label="응답 시간 p95" value={sec(c.latency_p95)} sub="문항의 95%가 이 시간 안" />
          <Tile label="응답 시간 평균" value={sec(c.latency)} sub="claude -p 실행 시간 포함" />
        </div>

        <details className="res-details">
          <summary>이 과제의 v0 시스템 프롬프트 보기</summary>
          <pre className="res-pre">{t.system}</pre>
        </details>
      </section>

      {t.matrices.map((m) => (
        <section className="card" key={m.name}>
          <CellMatrixView m={m} />
        </section>
      ))}

      <section className="card">
        <h2 className="card-title">많이 틀린 유형</h2>
        <div className="scroll">
          <table className="table res-table">
            <thead>
              <tr>
                <th className="l">항목</th>
                <th className="l">정답 → 예측</th>
                <th className="n">건수</th>
                <th className="l">예시 이슈 (최대 4건)</th>
              </tr>
            </thead>
            <tbody>
              {t.errors.map((e, i) => (
                <tr key={i}>
                  <td className="l">{e.field}</td>
                  <td className="l">
                    {e.gold} → {e.pred}
                  </td>
                  <td className="n">{e.n}</td>
                  <td className="l wrap">
                    {e.examples.map((x) => (
                      <span key={x.idx} className="res-line">
                        #{x.idx} {x.title}
                        {x.synthetic ? " (합성)" : ""}
                      </span>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card">
        <h2 className="card-title">어떤 기법을 추가하면 도움이 될까: 추론 과정</h2>
        <p className="notice">이 추론 글의 건수와 예시는 수정 전 정답(g1)을 보고 작성했다. 위의 지표 표는 현재 정답(g2)으로 계산한 값이라 서로 다를 수 있다.</p>
        <p className="res-note">
          이번 v0 결과, v0 시스템 프롬프트, 오답 이슈 본문만 근거로 추론했다. 이전 평가의 수치는 쓰지 않았다. <b>원인과 효과는 아직 시험하지
          않은 가설</b>이며 v1 평가에서 확인한다. {t.advice.read}
        </p>
        {t.advice.chains.map((c, i) => (
          <div className="res-adv" key={c.title}>
            <div className="t">
              {i + 1}. {c.title} <span className="tech">[{c.tag}]</span>
            </div>
            <ol className="res-chain">
              {c.steps.map(([k, v], j) => (
                <li key={j}>
                  <b>{k}</b> {v}
                </li>
              ))}
            </ol>
          </div>
        ))}
        <h3 className="res-h3">지금은 먼저 권하지 않는 기법</h3>
        <div className="scroll">
          <table className="table res-table">
            <thead>
              <tr>
                <th className="l">기법</th>
                <th className="l">이유</th>
              </tr>
            </thead>
            <tbody>
              {t.advice.skip.map(([k, v]) => (
                <tr key={k}>
                  <td className="l">{k}</td>
                  <td className="l wrap">{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

export default function V0Page() {
  const { data: d, error } = useJson<V0Data>("/api/results/v0");
  const [sel, setSel] = useState<string | null>(null);

  if (error) return <section className="card"><p className="error" role="alert">{error}</p></section>;
  if (!d) return <section className="card" aria-busy="true"><p className="muted">불러오는 중…</p></section>;
  if (d.error) return <section className="card"><p className="error" role="alert">{d.error}</p></section>;

  const current = d.tasks.find((t) => t.id === sel) ?? d.tasks[0];
  return (
    <div className="stack-xl">
      <header className="res-head">
        <p className="muted small">평가 결과</p>
        <h1 className="page-title">v0 평가 결과: 기법을 모두 끈 기본 시스템 프롬프트</h1>
        <div className="res-meta">
          <span>
            모델 <b>{d.model}</b>
          </span>
          <span>
            골든셋 <b>{d.n}건</b>(합성 보안 22건 포함)
          </span>
          <span>
            조합 <b>{d.config_id}</b>
          </span>
          <span>루브릭, Few-shot, 분해, 체이닝, CoT, 정보 부족 처리, 마크다운 모두 끔 (역할, 라벨·항목 이름, 구조화 출력은 유지)</span>
          <span>1회 실행</span>
        </div>
      </header>

      <section className="card">
        <h2 className="card-title">과제별 성능 요약: 정확도 · 비용 · 속도</h2>
        <div className="scroll">
          <table className="table res-table">
            <thead>
              <tr>
                <th className="l">과제</th>
                <th className="l">대표 정확도 지표</th>
                <th className="n">값</th>
                <th className="n">1,000건 비용</th>
                <th className="n">비용지수</th>
                <th className="n">p50</th>
                <th className="n">p95</th>
                <th className="n">문항당 호출</th>
              </tr>
            </thead>
            <tbody>
              {d.tasks
                .filter((t) => t.ready)
                .map((t) => {
                  const head = COLS[t.id].find(([k]) => k === HEADLINE[t.id]);
                  return (
                    <tr key={t.id}>
                      <td className="l">{t.title}</td>
                      <td className="l">{head?.[1]}</td>
                      <td className="n">{head ? fmtBy(head[2], t.metrics[head[0]]) : "–"}</td>
                      <td className="n">{usd(t.cost.usd_per_1k)}</td>
                      <td className="n">{won(t.cost.cost_idx)}</td>
                      <td className="n">{sec(t.cost.latency_p50)}</td>
                      <td className="n">{sec(t.cost.latency_p95)}</td>
                      <td className="n">{t.cost.calls}</td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
        </div>
        <p className="muted small res-foot">
          비용은 정가(입력 $0.10, 출력 $0.50 / 100만 토큰)로 환산한 값이며 실제 청구액이 아니다. 속도는 동시 8건으로 실행한 문항당 응답 시간이고(실행 설정값이며 응답 파일에는 기록되지 않았다) claude -p 실행 시간을 포함하며, 재시도로 버린 시간은 뺀다.
        </p>
      </section>

      <div>
        <div className="segmented" role="group" aria-label="과제 선택">
          {d.tasks.map((t) => (
            <button key={t.id} type="button" className="seg" aria-pressed={current.id === t.id} onClick={() => setSel(t.id)}>
              {t.title}
            </button>
          ))}
        </div>
      </div>

      <TaskPanel t={current} n={d.n} />
    </div>
  );
}
