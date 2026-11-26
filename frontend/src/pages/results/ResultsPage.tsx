import { useState } from "react";
import { CountMatrixView, f3, sgn, useJson, won, type CountMatrix } from "./shared";

/* 프롬프트 기법 평가 화면 (/results). 과제 탭(분류, 점수, 추출)과 참고 문서 탭. 데이터: /api/results */

interface Metric {
  key: string;
  name: string;
  fmt: string;
}
interface Perf {
  usd_per_1k: number;
  latency_p50: number;
  latency_p95: number;
}
interface Case {
  config_id: string;
  source_short: string;
  source_title: string;
  source_url: string;
  source_kind: string;
  techniques: string[];
  calls: number;
  is_lean: boolean;
  note: string;
  acc: number;
  acc_lo: number;
  acc_hi: number;
  primary_name: string;
  primary_all: number;
  primary_real: number;
  diff: number;
  diff_lo: number;
  diff_hi: number;
  cost: number;
  metrics: Record<string, number | null | undefined>;
  perf: Perf;
  errors: number;
  confusions: CountMatrix[];
}
interface Task {
  id: "classify" | "score" | "extract";
  title: string;
  help: string;
  metric_cols: Metric[];
  cases: Case[];
}
interface Source {
  id: string;
  title: string;
  short: string;
  kind: string;
  url: string;
  links: { label: string; url: string; seen: string }[];
  read: string;
  trust: string;
  found: string[];
  mapped: string;
  not_replicated: string[];
  tasks: string[];
  lean: boolean;
}
interface ClassifyAnalysis {
  n: number;
  n_cases: number;
  all_right: number;
  all_wrong: number;
  disagree: number;
  versus_lean: { source: string; case_only: number; lean_only: number }[];
  all_wrong_items: { gold: string; lean_pred: string; title: string; url: string | null }[];
}
interface ResultsData {
  model: string;
  n_items: string | number;
  n_cases: number;
  n_sources: number;
  tasks: Task[];
  sources: Source[];
  not_used: string[];
  classify_analysis: ClassifyAnalysis | null;
  error?: string;
}

const LOWER_BETTER = new Set(["mae", "parse_fail"]);
const NO_BEST = new Set(["abstain_rate", "parse_fail"]);
const VERDICT_TEXT = { base: "기준선", up: "높음", down: "낮음", none: "차이 없음" } as const;

type Verdict = keyof typeof VERDICT_TEXT;
function verdictOf(c: Case): Verdict {
  if (c.is_lean) return "base";
  if (c.diff_lo > 0) return "up";
  if (c.diff_hi < 0) return "down";
  return "none";
}
const fmt = (v: number | null | undefined, kind: string) => (v == null ? "-" : kind === "i" ? String(v) : Number(v).toFixed(3));
const byAcc = (t: Task) => [...t.cases].sort((x, y) => y.acc - x.acc);

function domain(cases: Case[]): [number, number] {
  const lo = Math.min(...cases.map((c) => c.acc_lo));
  const hi = Math.max(...cases.map((c) => c.acc_hi));
  return [Math.max(0, Math.floor((lo - 0.03) * 10) / 10), Math.min(1, Math.ceil((hi + 0.02) * 10) / 10)];
}

function Chips({ c }: { c: Case }) {
  return (
    <div className="chips">
      {c.is_lean ? <span className="chip">기준선</span> : null}
      {c.techniques.map((x) => (
        <span key={x} className="chip">
          {x}
        </span>
      ))}
      {c.calls > 1 ? <span className="chip">호출 {c.calls}번</span> : null}
    </div>
  );
}

function DocLabel({ c }: { c: Case }) {
  return (
    <>
      <span className="res-kind">{c.source_kind}</span>
      <a href={c.source_url} target="_blank" rel="noopener noreferrer">
        {c.source_title}
      </a>
    </>
  );
}

function Finding({ t }: { t: Task }) {
  const non = t.cases.filter((c) => !c.is_lean);
  const up = non.filter((c) => c.diff_lo > 0).length;
  const accs = t.cases.map((c) => c.acc);
  const lean = t.cases.find((c) => c.is_lean);
  const best = byAcc(t)[0];
  const verdict = up === 0 ? "기법을 더해도 이득이 입증되지 않았습니다." : "기준선보다 높다고 입증됐습니다.";
  return (
    <li>
      <b>{t.title}</b> 정확도 {f3(Math.min(...accs))}~{f3(Math.max(...accs))}
      {lean ? `, 짧은 프롬프트 ${f3(lean.acc)}` : ""}. 비교한 {non.length}개 중 {up}개가 {verdict} 가장 높은 값은 {best.source_short}(
      {f3(best.acc)}).
    </li>
  );
}

function AccuracyChart({ t, maxCost }: { t: Task; maxCost: number }) {
  const cases = byAcc(t);
  const [d0, d1] = domain(cases);
  const pos = (v: number) => ((v - d0) / (d1 - d0)) * 100;
  const ticks: number[] = [];
  for (let v = d0; v <= d1 + 1e-9; v += 0.1) ticks.push(Number(v.toFixed(2)));
  const lean = cases.find((c) => c.is_lean);
  const sec = t.metric_cols[1];
  return (
    <section className="card">
      <h2 className="card-title">정확도 비교</h2>
      <p className="muted small">{t.help}</p>
      <div className="res-row res-head-row" aria-hidden="true">
        <div className="muted small">참고 문서</div>
        <div className="muted small">사용한 기법</div>
        <div className="res-axis">
          {ticks.map((v) => (
            <span key={v} style={{ left: `${pos(v)}%` }}>
              {v.toFixed(1)}
            </span>
          ))}
        </div>
        <div className="num muted small">정확도</div>
        <div className="num muted small">{sec?.name}</div>
        <div className="num muted small">비용 지수</div>
        <div className="num muted small">기준선 대비</div>
      </div>
      {cases.map((c) => {
        const v = verdictOf(c);
        const dotCls = v === "base" ? "base" : v === "up" ? "fill" : "hollow";
        return (
          <div className="res-row" key={c.config_id + c.source_short}>
            <div className="res-doc">
              <DocLabel c={c} />
            </div>
            <Chips c={c} />
            <div className="plot" tabIndex={0} aria-label={`${c.source_short} 정확도 ${f3(c.acc)}, 구간 ${f3(c.acc_lo)}에서 ${f3(c.acc_hi)}`}>
              {ticks.map((g) => (
                <i key={g} className="grid" style={{ left: `${pos(g)}%` }} />
              ))}
              {lean ? <i className="refline" style={{ left: `${pos(lean.acc)}%` }} /> : null}
              <i className={`ci ${v === "base" ? "base" : ""}`} style={{ left: `${pos(c.acc_lo)}%`, width: `${pos(c.acc_hi) - pos(c.acc_lo)}%` }} />
              <i className={`dot ${dotCls}`} style={{ left: `${pos(c.acc)}%` }} title={`${c.source_short} ${f3(c.acc)}`} />
            </div>
            <div className="num main">{f3(c.acc)}</div>
            <div className="num">
              {fmt(c.metrics[sec.key], sec.fmt)}
            </div>
            <div className="num">
              {won(c.cost)}
              <span className="res-costbar">
                <i style={{ width: `${(c.cost / maxCost) * 100}%` }} />
              </span>
            </div>
            <div className={`num res-diff ${v === "up" ? "up" : ""}`}>
              {v === "base" ? "—" : sgn(c.diff)}
              <small>{VERDICT_TEXT[v]}</small>
            </div>
          </div>
        );
      })}
    </section>
  );
}

function CompareTable({ t }: { t: Task }) {
  const cases = byAcc(t);
  const best: Record<string, number> = {};
  t.metric_cols.forEach((k) => {
    if (NO_BEST.has(k.key)) return;
    const vals = cases.map((c) => c.metrics[k.key]).filter((v): v is number => v != null);
    if (vals.length) best[k.key] = LOWER_BETTER.has(k.key) ? Math.min(...vals) : Math.max(...vals);
  });
  return (
    <section className="card">
      <h2 className="card-title">문서별 평가 지표 비교</h2>
      <p className="muted small">
        행이 문서(케이스)이고 열이 지표입니다. 지표마다 가장 좋은 값은 파란 굵은 글씨입니다. 정확도 구간이 겹치면 값이 달라도 우열을 말할 수
        없습니다.
      </p>
      <div className="scroll">
        <table className="table res-table">
          <thead>
            <tr>
              <th className="l">참고 문서</th>
              <th className="l">사용한 기법</th>
              <th className="l">참고한 내용</th>
              {t.metric_cols.map((k) => (
                <th key={k.key} className="n">
                  {k.name}
                </th>
              ))}
              <th className="n">정확도 95% 구간</th>
              <th className="n">합성 제외 {cases[0]?.primary_name}</th>
              <th className="n">기준선과의 차이 [95% 구간]</th>
              <th className="n">비용 지수</th>
              <th className="n">1,000건 비용($)</th>
              <th className="n">속도 p50(초)</th>
              <th className="n">속도 p95(초)</th>
              <th className="n">호출</th>
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.config_id + c.source_short} className={c.is_lean ? "lean" : ""}>
                <td className="l docc">
                  <DocLabel c={c} />
                  <div className="res-small">조합 {c.config_id}</div>
                </td>
                <td className="l">
                  <Chips c={c} />
                </td>
                <td className="l notec">{c.note}</td>
                {t.metric_cols.map((k) => {
                  const v = c.metrics[k.key];
                  const isBest = best[k.key] !== undefined && v === best[k.key];
                  return (
                    <td key={k.key} className={`n ${isBest ? "best" : ""}`}>
                      {fmt(v, k.fmt)}
                    </td>
                  );
                })}
                <td className="n">
                  [{f3(c.acc_lo)}, {f3(c.acc_hi)}]
                </td>
                <td className="n">{f3(c.primary_real)}</td>
                <td className="n">{c.is_lean ? "—" : `${sgn(c.diff)} [${sgn(c.diff_lo)}, ${sgn(c.diff_hi)}]`}</td>
                <td className="n">{won(c.cost)}</td>
                <td className="n">{c.perf.usd_per_1k.toFixed(3)}</td>
                <td className="n">{c.perf.latency_p50.toFixed(1)}</td>
                <td className="n">{c.perf.latency_p95.toFixed(1)}</td>
                <td className="n">{c.calls}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ClassifyAnalysis({ d }: { d: ResultsData }) {
  const a = d.classify_analysis;
  const t = d.tasks.find((x) => x.id === "classify");
  if (!a || !t) return null;
  const lean = t.cases.find((c) => c.is_lean);
  const best = byAcc(t)[0];
  const gap = lean ? Math.round(Math.abs(best.acc - lean.acc) * a.n) : 0;
  const pct = Math.round((a.disagree / a.n) * 100);
  return (
    <section className="card">
      <h2 className="card-title">분류에서 기법이 이득을 못 보인 이유</h2>
      <p className="muted small">
        "기법 없는 프롬프트가 가장 좋다"가 아니라 "기법이 이득을 보이지 못했다"가 데이터에 맞는 표현입니다. 가장 높은 값({best.source_short}{" "}
        {f3(best.acc)})과 짧은 프롬프트({lean ? f3(lean.acc) : "-"})의 차이는 {gap}건이고, 구간이 겹칩니다.
      </p>
      <ul className="res-list">
        <li>
          <b>대부분의 이슈는 케이스와 무관하게 같은 답이 나옵니다.</b> {a.n_cases}개 케이스가 같은 {a.n}건을 판정했을 때 {a.all_right}건은
          모두 맞혔고 {a.all_wrong}건은 모두 틀렸습니다. 케이스마다 갈린 이슈는 {a.disagree}건({pct}%)뿐이라, 기법이 결과를 바꿀 수 있는 범위가
          이만큼입니다.
        </li>
        <li>
          <b>갈린 이슈 안에서도 좋아진 쪽과 나빠진 쪽이 비슷합니다.</b>
          <ul className="res-list" style={{ marginTop: 6 }}>
            {a.versus_lean.map((v) => (
              <li key={v.source}>
                {d.sources.find((s) => s.id === v.source)?.short ?? v.source}: 이 케이스만 맞힌 {v.case_only}건, 짧은 프롬프트만 맞힌{" "}
                {v.lean_only}건
              </li>
            ))}
          </ul>
          몇 건 단위 차이는 우연으로 설명됩니다.
        </li>
        <li>
          <b>모든 케이스가 틀린 {a.all_wrong}건은 프롬프트로 고쳐지지 않았습니다.</b> 아래 목록을 보면 정답 라벨이 글 내용과 어긋나 보이는 건이
          많습니다(예: 키보드 포커스를 다루는 기능 요청의 정답이 '접근성'). 정답이 메인테이너가 붙인 GitHub 라벨이라 우리 라벨 정의와 경계가
          다른 것일 수 있습니다. 이건 목록을 읽고 한 추정이고, 라벨을 사람이 검증한 것은 아닙니다.
        </li>
        <li>
          <b>아직 확인하지 않은 가설.</b> 모델이 이미 이 도메인을 잘 알고(thinking이 기본으로 켜져 있음) 라벨 이름이 자명해서 기준표와 예시가
          더할 정보가 적다는 설명이 가능하지만, 이 평가만으로는 검증되지 않습니다.
        </li>
      </ul>
      <h3 className="res-h3">모든 케이스가 틀린 {a.all_wrong}건</h3>
      <div className="scroll">
        <table className="table">
          <thead>
            <tr>
              <th className="l">정답 라벨</th>
              <th className="l">짧은 프롬프트의 예측</th>
              <th className="l">이슈 제목(원문 링크)</th>
            </tr>
          </thead>
          <tbody>
            {a.all_wrong_items.map((x) => (
              <tr key={x.title}>
                <td className="l">{x.gold}</td>
                <td className="l">{x.lean_pred}</td>
                <td className="l wrap">
                  {x.url ? (
                    <a href={x.url} target="_blank" rel="noopener noreferrer">
                      {x.title}
                    </a>
                  ) : (
                    x.title
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ConfusionGrid({ t }: { t: Task }) {
  return (
    <section className="card">
      <h2 className="card-title">문서별 혼동 행렬</h2>
      <p className="muted small">행은 정답, 열은 예측입니다. 칸의 색은 그 정답 행 안에서 차지하는 비율이고, 테두리 칸이 맞은 경우입니다. 정확도 순서대로 나열했습니다.</p>
      <div className="res-grid-cards">
        {byAcc(t).map((c) => (
          <div className="res-card" key={c.config_id + c.source_short}>
            <div className="res-doc">
              <DocLabel c={c} />
            </div>
            <Chips c={c} />
            {c.confusions.map((m) => (
              <div key={m.name} style={{ marginTop: 10 }}>
                <CountMatrixView m={m} />
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

function SourcesPanel({ d }: { d: ResultsData }) {
  const list = (xs: string[]) =>
    xs && xs.length ? (
      <ul>
        {xs.map((x) => (
          <li key={x}>{x}</li>
        ))}
      </ul>
    ) : (
      "없음"
    );
  return (
    <>
      <div className="notice">
        <b>이번에는 문서마다 전문을 읽고 케이스를 다시 만들었습니다.</b> 아래 각 문서에 링크, 읽은 범위, 못 읽은 부분, 문서가 실제로 말한 내용을
        적었습니다. 이전에 검색 요약만 보고 만든 케이스는 폐기했습니다(NLBSE 케이스 삭제, 서베이에 없는 인용 정정).
        <br />
        심사를 거쳤다고 확인한 것은 MSR 2024 논문 한 편입니다(저자 공개 프리프린트로 읽음). 나머지 논문은 문서에 venue나 심사 여부가 적혀 있지
        않습니다. 케이스로 쓰지 못한 출처는 다음과 같습니다.
        <ul className="res-list" style={{ marginTop: 6 }}>
          {d.not_used.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      </div>
      {d.sources.map((s) => (
        <article className="res-src" id={`src-${s.id.replace(/\./g, "-")}`} key={s.id}>
          <h3 className="res-h3">
            <span className="res-kind">{s.kind}</span> {s.title}
          </h3>
          <dl>
            {s.links.length ? (
              <>
                <dt>링크와 내가 본 범위</dt>
                <dd>
                  <ul>
                    {s.links.map((l) => (
                      <li key={l.url}>
                        <a href={l.url} target="_blank" rel="noopener noreferrer">
                          {l.label}
                        </a>{" "}
                        <span className={`res-seen ${/열지 못함/.test(l.seen) ? "bad" : ""}`}>{l.seen}</span>
                        <div className="res-small">{l.url}</div>
                      </li>
                    ))}
                  </ul>
                </dd>
              </>
            ) : null}
            <dt>읽은 범위</dt>
            <dd>{s.read}</dd>
            <dt>문서가 실제로 말한 것</dt>
            <dd>{list(s.found)}</dd>
            <dt>우리 케이스로 옮긴 방식</dt>
            <dd>{s.mapped}</dd>
            <dt>옮기지 못한 것</dt>
            <dd>{list(s.not_replicated)}</dd>
            <dt>신뢰 수준</dt>
            <dd>{s.trust}</dd>
            <dt>평가한 과제</dt>
            <dd>
              {s.tasks.length
                ? s.tasks.map((x) => d.tasks.find((t) => t.id === x)?.title ?? x).join(", ")
                : "없음(케이스를 만들지 않음)"}
              {s.lean ? " (다른 문서 케이스와 짝지어 비교하는 기준선)" : ""}
            </dd>
          </dl>
        </article>
      ))}
    </>
  );
}

function Notes() {
  const items = [
    "정확도의 95% 구간은 골든셋 200건에서의 흔들림입니다. 구간이 겹치거나 차이가 3%p 안쪽이면 케이스끼리 우열을 말할 수 없습니다.",
    "점수와 추출의 정답은 모델 한 명이 라벨링한 것이고 사람 확인이 없습니다. 절대 수치보다 케이스 사이의 비교로 읽어야 합니다.",
    "각 케이스는 문서를 전문으로 읽고 옮긴 것이지만, 문서가 프롬프트 원문을 공개하지 않았거나 그림에만 있는 경우에는 서술한 설계를 우리 과제로 옮긴 해석입니다. 문서마다 해석한 부분과 옮기지 못한 부분은 참고 문서 탭에 적었습니다. 대부분의 논문은 과제(코드 diff, 논문 초록, 계약서 등)와 모델이 우리와 다릅니다.",
    "합성 보안 22건이 전체 200건에 섞여 있습니다. 합성 제외 값은 실제 이슈 178건만의 값입니다.",
    "비용 지수는 입력 토큰 + 5 × 출력 토큰의 평균입니다. 2호출 케이스는 두 호출을 합친 값입니다.",
    "1,000건 비용은 캐시 할인과 캐시 쓰기 할증을 빼고 정가(입력 $0.10, 출력 $0.50 / 100만 토큰)로 환산한 값이며 실제 청구액이 아닙니다.",
    "속도는 문항당 응답 시간이며 claude -p 실행 시간을 포함하고 재시도로 버린 시간은 뺍니다. 동시 실행 수와 실행 시점이 응답에 기록되지 않은 결과라서 케이스 사이의 속도 차이는 참고만 하세요.",
  ];
  return (
    <section className="card">
      <h2 className="card-title">읽을 때 주의할 점</h2>
      <ul className="res-list">
        {items.map((x) => (
          <li key={x}>{x}</li>
        ))}
      </ul>
    </section>
  );
}

const TABS = [
  { key: "classify", label: "분류" },
  { key: "score", label: "점수" },
  { key: "extract", label: "추출" },
  { key: "sources", label: "참고 문서" },
] as const;
type TabKey = (typeof TABS)[number]["key"];

export default function ResultsPage() {
  const { data: d, error } = useJson<ResultsData>("/api/results");
  const [tab, setTab] = useState<TabKey>("classify");

  if (error) return <section className="card"><p className="error" role="alert">{error}</p></section>;
  if (!d) return <section className="card" aria-busy="true"><p className="muted">불러오는 중…</p></section>;
  if (!d.tasks.length) return <section className="card"><p className="error" role="alert">{d.error || "결과가 없습니다."}</p></section>;

  const errors = d.tasks.flatMap((t) => t.cases).reduce((s, c) => s + c.errors, 0);
  const task = d.tasks.find((t) => t.id === tab);
  const maxCost = Math.max(...d.tasks.flatMap((x) => x.cases.map((c) => c.cost)));

  return (
    <div className="stack-xl">
      <header className="res-head">
        <p className="muted small">평가 결과</p>
        <h1 className="page-title">프롬프트 기법 평가</h1>
        <p className="muted">
          VS Code 이슈 트리아지의 분류·점수·추출에서, 논문과 공식 문서가 추천하는 조합을 문서마다 하나의 케이스로 만들어 같은 이슈 200건에서
          비교한 결과입니다.
        </p>
        <div className="res-meta">
          <span>
            모델 <b>{d.model}</b>
          </span>
          <span>
            평가 이슈 <b>{d.n_items}건</b>
          </span>
          <span>
            케이스 <b>{d.n_cases}개</b> (문서 {d.n_sources}개)
          </span>
          <span>
            오류 <b>{errors}건</b>
          </span>
        </div>
      </header>

      <div>
        <div className="segmented" role="tablist" aria-label="과제별 결과">
          {TABS.map((t) => {
            const count = t.key === "sources" ? null : d.tasks.find((x) => x.id === t.key)?.cases.length;
            return (
              <button key={t.key} type="button" role="tab" className="seg" aria-selected={tab === t.key} aria-pressed={tab === t.key} onClick={() => setTab(t.key)}>
                {count != null ? `${t.label} (${count})` : t.label}
              </button>
            );
          })}
        </div>
      </div>

      {tab === "sources" ? (
        <SourcesPanel d={d} />
      ) : task ? (
        <>
          <section className="card">
            <ul className="res-list">
              <Finding t={task} />
            </ul>
            <div className="res-legend" aria-label="범례">
              <span>
                <i className="res-sw fill" />
                가장 짧은 프롬프트보다 높음(차이 구간이 0 위)
              </span>
              <span>
                <i className="res-sw hollow" />
                차이가 입증되지 않음
              </span>
              <span>
                <i className="res-sw ref" />
                기준선(가장 짧은 프롬프트)
              </span>
              <span>
                <i className="res-sw ci" />
                정확도 95% 구간
              </span>
            </div>
          </section>
          <AccuracyChart t={task} maxCost={maxCost} />
          <CompareTable t={task} />
          {task.id === "classify" ? <ClassifyAnalysis d={d} /> : null}
          <ConfusionGrid t={task} />
          <Notes />
        </>
      ) : null}
    </div>
  );
}
