import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { CountMatrixView, Tile, num, pct, sec, usd, useJson } from "./shared";

/* 새 판정 기준의 평가 화면 (/results/rules). 데이터: /api/results/rules */

interface Rate { k: number; n: number; value: number | null; ci: [number, number] }
interface Prf { tp: number; fp: number; fn: number; support: number; precision: number | null; recall: number | null; f1: number | null }
interface Cost { in_tok: number; out_tok: number; usd_per_1k: number; calls: number; latency: number; latency_p50: number; latency_p95: number }
interface TaskCost extends Cost { n: number; errors: number; cache_read_share: number }
interface ScoreM {
  per_item: Record<string, { accuracy: Rate; met: Prf; missing: Prf }>;
  items_exact: Rate; score_accuracy: Rate; missing_all: Prf; score_confusion: number[][];
}
interface Wrong { field: string; gold: boolean | string | string[]; pred: boolean | string | string[]; evidence: string }
interface Diff { n: number; before: number; after: number; fixed: string[]; broken: string[]; p: number }
interface Comparison { against: string; tasks: Record<string, Diff> }
interface RulesData {
  runs: string[];
  boundary: null | { n: number; gold_version: string; headline: (Rate & { task: string; name: string })[]; compare: Comparison[] };
  variance: { run: string; changed_predictions: Record<string, { n: number; changed: string[] }>; tasks: Record<string, Diff> }[];
  types: string[];
  headline: (Rate & { task: string; name: string })[];
  analysis: null | { by: string; notes?: string[]; total_wrong_judgments: number | null; groups: { title: string; count: number; ids: string[]; kind: string; detail: string }[] };
  summary: {
    run: string; prompts: Record<string, string>; new_calls: Record<string, number>; note: string;
    gold_version: string; model: string; workers: number; n: number; date: string; speed_cap_p95_sec: number;
    classify: { type_accuracy: Rate; type_macro_f1: number; per_type: Record<string, Prf>; tags: Record<string, Prf>; confusion: number[][] };
    symptom: { exact_set: Rate; exact_single: Rate; exact_multi: Rate; micro: Prf; macro_f1: number; per_label: Record<string, Prf>; gold_mean_count: number; pred_mean_count: number };
    score_defect: ScoreM;
    score_feature: ScoreM;
    flow: { type_accuracy: Rate; symptoms_exact_defects: Rate; score_accuracy_scored: Rate; whole_issue_exact: Rate; whole_by_difficulty: Record<string, Rate> };
    cost_speed: { per_task: Record<string, TaskCost>; flow: Cost & { within_cap: Rate; by_type: Record<string, Cost> } };
    errors: { id: string; difficulty: string; title: string; wrong: Wrong[] }[];
    compare?: Comparison[];
  };
}

const TASK_NAMES: Record<string, string> = { classify: "분류", symptom: "증상", score_defect: "결함 정보 항목", score_feature: "기능 요청 정보 항목", flow: "전체 흐름" };
const TABS = ["classify", "symptom", "score_defect", "score_feature", "flow"];

const ratio = (r: Rate) => `${r.k}/${r.n}`;
const range = (r: Rate) => `${pct(r.ci[0])} ~ ${pct(r.ci[1])}`;
const show = (v: Wrong["gold"]) => (typeof v === "boolean" ? (v ? "있음" : "없음") : Array.isArray(v) ? v.join(", ") : v);

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="scroll">
      <table className="table res-table">
        <thead>
          <tr>{head.map((h, i) => <th key={h} className={i ? "n" : "l"}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{row.map((c, j) => <td key={j} className={j ? "n" : "l"}>{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const rateTable = (items: [string, Rate][]) => (
  <Table head={["지표", "맞은 건수", "비율", "95% 구간"]} rows={items.map(([n, r]) => [n, ratio(r), pct(r.value), range(r)])} />
);
const prfTable = (items: [string, Prf][], first = "보기") => (
  <Table
    head={[first, "정답 수", "맞힘", "잘못 붙임", "놓침", "precision", "recall", "F1"]}
    rows={items.map(([n, v]) => [n, v.support, v.tp, v.fp, v.fn, num(v.precision), num(v.recall), num(v.f1)])}
  />
);

const KEY_NAMES: Record<string, string> = {
  classify: "분류 (유형+태그)", symptom: "증상 목록", score_defect: "결함 항목 4개", score_feature: "기능 항목 3개", flow: "글 단위 (전체 흐름)",
};
const keyName = (k: string) => (k.includes(":") ? `└ ${k.split(":")[1]}` : KEY_NAMES[k]);

function CompareTable({ tasks }: { tasks: Record<string, Diff> }) {
  return (
    <Table
      head={["비교 단위", "글 수", "이전 정답", "이번 정답", "고침", "새 오답", "p", "고친 글", "새로 틀린 글"]}
      rows={Object.entries(tasks)
        .filter(([k, c]) => !k.includes(":") || c.fixed.length || c.broken.length)
        .map(([k, c]) => [keyName(k), c.n, c.before, c.after, c.fixed.length, c.broken.length, c.p.toFixed(3), c.fixed.join(" ") || "–", c.broken.join(" ") || "–"])}
    />
  );
}

function ScorePanel({ m }: { m: ScoreM }) {
  const names = Object.keys(m.per_item);
  return (
    <>
      {rateTable([["항목 모두 일치", m.items_exact], ["점수 일치", m.score_accuracy], ...names.map((n): [string, Rate] => [`${n} 일치`, m.per_item[n].accuracy])])}
      <h3 className="res-h3">없는 항목을 찾아내는 성능 (되물을 항목)</h3>
      <p className="muted small">여기서 "맞힘"은 실제로 없는 항목을 없다고 한 건수입니다.</p>
      {prfTable([...names.map((n): [string, Prf] => [n, m.per_item[n].missing]), ["전체", m.missing_all]], "항목")}
      <CountMatrixView m={{ name: "점수", rows: ["0점", "1점", "2점"], cols: ["0점", "1점", "2점"], counts: m.score_confusion }} />
    </>
  );
}

export default function RulesPage() {
  const [pick, setPick] = useState<string | null>(null);
  const [tab, setTab] = useState("classify");
  const { data, error } = useJson<RulesData>(pick ? `/api/results/rules?run=${pick}` : "/api/results/rules");

  if (error) return <section className="card"><p className="error" role="alert">{error}</p></section>;
  if (!data) return <section className="card" aria-busy="true"><p className="muted">불러오는 중…</p></section>;
  const s = data.summary;
  const { classify: c, symptom: y, flow: f } = s;
  const cs = s.cost_speed;
  const wrong = s.errors.filter((e) => e.wrong.length);
  const taskWrong = (id: string) => {
    const fields: Record<string, (w: Wrong) => boolean> = {
      classify: (w) => ["유형", "접근성", "보안"].includes(w.field),
      symptom: (w) => w.field === "증상",
      score_defect: (w) => Object.keys(s.score_defect.per_item).includes(w.field),
      score_feature: (w) => Object.keys(s.score_feature.per_item).includes(w.field),
    };
    return wrong.flatMap((e) => e.wrong.filter(fields[id] ?? (() => false)).map((w) => ({ ...w, id: e.id, title: e.title })));
  };

  return (
    <div className="stack-xl">
      <header className="res-head">
        <p className="muted small">평가 결과 (새 판정 기준)</p>
        <h1 className="page-title">{s.run} 평가</h1>
        <div className="res-meta">
          <span>모델 <b>{s.model}</b></span>
          <span>검증셋 <b>{s.n}건</b></span>
          <span>동시 호출 <b>{s.workers}</b></span>
          <span>실행 <b>{s.date.slice(0, 16).replace("T", " ")}</b></span>
        </div>
        <p className="res-note">
          검증셋 결과이며 처음 보는 글에 대한 성능이 아닙니다. 검증셋은 합성 글이고, 정답은 프롬프트의 바탕과 같은 지침으로 모델이 달았으며 사람이 확인하지 않았습니다.
        </p>
        <p className="muted small">
          예전 기준의 결과(위 수치와 비교하지 않음): <Link to="/results/ladder">버전 비교</Link> · <Link to="/results">기법 평가</Link> · <Link to="/results/v0">예전 v0</Link>
        </p>
      </header>

      {data.runs.length > 1 ? (
        <div className="segmented" role="group" aria-label="평가 실행 선택">
          {data.runs.map((r) => (
            <button key={r} type="button" className="seg" aria-pressed={s.run === r} onClick={() => setPick(r)}>{r}</button>
          ))}
        </div>
      ) : null}

      {data.analysis?.notes ? (
        <section className="card">
          <h2 className="card-title">읽기 전에</h2>
          <ul className="res-list">{data.analysis.notes.map((n) => <li key={n}>{n}</li>)}</ul>
        </section>
      ) : null}

      <section className="card">
        <h2 className="card-title">이번 실행의 프롬프트 조합</h2>
        <p className="muted small">변경: {s.note}. 새 호출이 0인 과제는 앞 실행의 응답을 그대로 씁니다.</p>
        <Table
          head={["과제", "프롬프트 파일", "새 호출"]}
          rows={Object.entries(s.prompts).map(([t, v]) => [TASK_NAMES[t], `${t}_${v}`, s.new_calls[t] ?? 0])}
        />
      </section>

      <section className="card">
        <h2 className="card-title">성능 요약: 정확도 · 비용 · 속도</h2>
        <div className="kpis">
          <Tile label="분류 유형 정확도" value={pct(c.type_accuracy.value)} sub={ratio(c.type_accuracy)} />
          <Tile label="증상 목록 완전 일치" value={pct(y.exact_set.value)} sub={ratio(y.exact_set)} />
          <Tile label="결함 점수 정확도" value={pct(s.score_defect.score_accuracy.value)} sub={ratio(s.score_defect.score_accuracy)} />
          <Tile label="기능 점수 정확도" value={pct(s.score_feature.score_accuracy.value)} sub={ratio(s.score_feature.score_accuracy)} />
          <Tile label="글 단위 완전 일치" value={pct(f.whole_issue_exact.value)} sub="전체 흐름" />
          <Tile label="글 1건 p95" value={sec(cs.flow.latency_p95)} sub={`${s.speed_cap_p95_sec}초 이내 ${ratio(cs.flow.within_cap)}`} />
          <Tile label="1,000건 비용(정가)" value={usd(cs.flow.usd_per_1k)} sub={`글당 호출 ${cs.flow.calls.toFixed(2)}번`} />
        </div>
        {rateTable(data.headline.map((h): [string, Rate] => [`${TASK_NAMES[h.task]}: ${h.name}`, h]))}
      </section>

      {(s.compare ?? []).map((c) => (
        <section className="card" key={c.against}>
          <h2 className="card-title">{c.against}와 글별 비교</h2>
          <p className="muted small">같은 글을 같은 정답({s.gold_version})으로 채점했습니다. p는 짝지은 정확 검정의 양측 값입니다. 앞 실행의 오답을 보고 고쳤으므로 새 글에서의 효과보다 크게 나올 수 있습니다.</p>
          <CompareTable tasks={c.tasks} />
        </section>
      ))}

      {data.boundary ? (
        <section className="card">
          <h2 className="card-title">경계 글 {data.boundary.n}건</h2>
          <p className="muted small">약점의 경계만 모은 새 합성 글입니다. 실제 비율이 아니며 검증셋과 합치지 않습니다.</p>
          {rateTable(data.boundary.headline.map((h): [string, Rate] => [`${TASK_NAMES[h.task]}: ${h.name}`, h]))}
          {data.boundary.compare.map((c) => (
            <div key={c.against}>
              <h3 className="res-h3">경계 글에서 {c.against}와 비교</h3>
              <CompareTable tasks={c.tasks} />
            </div>
          ))}
        </section>
      ) : null}

      {data.variance.map((v) => (
        <section className="card" key={v.run}>
          <h2 className="card-title">변동 측정: {v.run} 조합을 한 번 더 실행</h2>
          <p className="muted small">프롬프트를 바꾸지 않아도 판정이 달라진 글입니다. 한 번만 잰 값입니다.</p>
          <Table
            head={["과제", "다시 부른 글", "판정이 달라진 글", "글"]}
            rows={Object.entries(v.changed_predictions).map(([t, x]) => [TASK_NAMES[t], x.n, x.changed.length, x.changed.join(" ") || "–"])}
          />
        </section>
      ))}

      {data.analysis ? (
        <section className="card">
          <h2 className="card-title">오답 분석{data.analysis.total_wrong_judgments ? ` (틀린 판정 ${data.analysis.total_wrong_judgments}개)` : " (검증셋과 경계 글의 남은 오답)"}</h2>
          <p className="muted small">{data.analysis.by}</p>
          <Table head={["오답 유형", "건수", "구분", "글"]} rows={data.analysis.groups.map((g) => [g.title, g.count, g.kind, g.ids.join(", ")])} />
          <ul className="res-list">
            {data.analysis.groups.map((g) => <li key={g.title}><b>{g.title}</b>: {g.detail}</li>)}
          </ul>
        </section>
      ) : null}

      <div className="segmented" role="group" aria-label="과제 선택">
        {TABS.map((t) => (
          <button key={t} type="button" className="seg" aria-pressed={tab === t} onClick={() => setTab(t)}>{TASK_NAMES[t]}</button>
        ))}
      </div>

      <section className="card">
        <h2 className="card-title">{TASK_NAMES[tab]}</h2>
        {tab === "classify" ? (
          <>
            <p className="muted small">macro-F1 {num(c.type_macro_f1)}</p>
            <CountMatrixView m={{ name: "유형", rows: data.types, cols: data.types, counts: c.confusion }} />
            <h3 className="res-h3">유형별</h3>
            {prfTable(Object.entries(c.per_type), "유형")}
            <h3 className="res-h3">태그</h3>
            {prfTable(Object.entries(c.tags), "태그")}
          </>
        ) : null}
        {tab === "symptom" ? (
          <>
            {rateTable([["목록 완전 일치", y.exact_set], ["증상 1개인 글", y.exact_single], ["증상 2개 이상인 글", y.exact_multi]])}
            <p className="muted small">
              글당 증상 수: 정답 {num(y.gold_mean_count, 2)}, 예측 {num(y.pred_mean_count, 2)} · 전체 precision {num(y.micro.precision)}, recall {num(y.micro.recall)} · macro-F1 {num(y.macro_f1)}
            </p>
            {prfTable(Object.entries(y.per_label).filter(([, v]) => v.support || v.fp))}
          </>
        ) : null}
        {tab === "score_defect" ? <ScorePanel m={s.score_defect} /> : null}
        {tab === "score_feature" ? <ScorePanel m={s.score_feature} /> : null}
        {tab === "flow" ? (
          <>
            <p className="muted small">모델이 분류한 유형으로 갈라 부른 결과입니다.</p>
            {rateTable([
              ["유형 일치", f.type_accuracy], ["증상 목록 일치 (정답 결함)", f.symptoms_exact_defects], ["점수 일치 (점수가 있는 글)", f.score_accuracy_scored],
              ["글 단위 완전 일치", f.whole_issue_exact], ...Object.entries(f.whole_by_difficulty).map(([d, r]): [string, Rate] => [`글 단위 완전 일치: 난이도 ${d}`, r]),
            ])}
          </>
        ) : (
          <details className="res-details">
            <summary>이 과제의 오답 {taskWrong(tab).length}건</summary>
            <div className="scroll">
              <table className="table">
                <thead>
                  <tr><th className="l">글</th><th className="l">항목</th><th className="l">정답</th><th className="l">예측</th><th className="l">모델이 적은 근거</th></tr>
                </thead>
                <tbody>
                  {taskWrong(tab).map((w) => (
                    <tr key={`${w.id}-${w.field}`}>
                      <td className="l wrap">{w.id} {w.title}</td>
                      <td className="l">{w.field}</td>
                      <td className="l">{show(w.gold)}</td>
                      <td className="l">{show(w.pred)}</td>
                      <td className="l wrap">{w.evidence}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        )}
      </section>

      <section className="card">
        <h2 className="card-title">비용과 속도</h2>
        <p className="muted small">
          비용은 캐시 할인과 쓰기 할증 없이 정가로 환산한 값입니다. 전체 흐름 시간은 분류 시간에, 동시에 부르는 둘째 단계 중 긴 쪽을 더한 계산값입니다.
        </p>
        <Table
          head={["호출", "건수", "오류", "입력 토큰", "캐시에서 읽은 비율", "출력 토큰", "1,000건 비용", "p50", "p95"]}
          rows={Object.entries(cs.per_task).map(([t, v]) => [
            TASK_NAMES[t], v.n, v.errors, Math.round(v.in_tok), pct(v.cache_read_share), Math.round(v.out_tok), usd(v.usd_per_1k), sec(v.latency_p50), sec(v.latency_p95),
          ])}
        />
        <h3 className="res-h3">글 1건의 전체 흐름</h3>
        <Table
          head={["모델 분류", "1,000건 비용", "호출 수", "p50", "p95"]}
          rows={[["전체", cs.flow] as [string, Cost], ...Object.entries(cs.flow.by_type)].map(([n, v]) => [
            n, usd(v.usd_per_1k), v.calls.toFixed(2), sec(v.latency_p50), sec(v.latency_p95),
          ])}
        />
      </section>
    </div>
  );
}
