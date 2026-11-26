import { useState } from "react";
import { CellMatrixView, pct, sec, useJson, usd, won, type CellMatrix } from "./shared";

/* 버전 비교 화면 (/results/ladder). 데이터: /api/results/ladder */

interface Cost {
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
type Scores = Record<string, number | null | undefined>;
interface Example {
  idx: number;
  title: string;
  synthetic: boolean;
  gold: string;
  v0: string;
  new: string;
  upstream: string | null;
}
interface LadderTask {
  id: "classify" | "extract" | "score";
  title: string;
  repeat: { value: number; diff: number; diff_ci: number[]; changed_pred: number } | null;
  primary: string;
  reused_v0: boolean;
  v0: Scores;
  new: Scores;
  v0_real: Scores;
  new_real: Scores;
  diff: number;
  diff_ci: number[];
  fixed: Example[];
  broken: Example[];
  changed_pred: number;
  errors: number;
  cost_v0: Cost;
  cost_new: Cost;
  matrices_v0: CellMatrix[];
  matrices_new: CellMatrix[];
  system_v0: string;
  system_new: string;
}
interface LadderData {
  model: string;
  n: number;
  version: string;
  gold_version: string;
  change: string;
  tasks: LadderTask[];
  speed_cap_p95_sec: number;
  speed_cap_met: boolean;
  flow_v0: Cost;
  flow_new: Cost;
  error?: string;
}

const NAMES: Record<string, string> = {
  acc: "정확도",
  qwk: "QWK",
  acc_os_and_symptom: "OS+증상 동시",
  macro_f1: "macro-F1",
  exact: "완전일치",
  mae: "MAE (낮을수록 좋음)",
  acc_os: "OS 정확도",
  acc_symptom: "증상 정확도",
  macro_f1_symptom: "증상 macro-F1",
  parse_fail: "파싱 실패",
};
const COLS: Record<string, string[]> = {
  classify: ["acc", "macro_f1", "parse_fail"],
  score: ["qwk", "exact", "mae", "parse_fail"],
  extract: ["acc_os_and_symptom", "acc_os", "acc_symptom", "macro_f1_symptom", "parse_fail"],
};
const PLAIN = ["qwk", "mae", "macro_f1", "macro_f1_symptom"];

const val = (k: string, v: number | null | undefined) =>
  v == null ? "–" : k === "parse_fail" ? String(v) : PLAIN.includes(k) ? v.toFixed(3) : pct(v);
const delta = (k: string, v: number) =>
  `${v > 0 ? "+" : ""}${PLAIN.includes(k) ? v.toFixed(3) : k === "parse_fail" ? String(v) : `${(v * 100).toFixed(1)}%p`}`;
function verdict(t: LadderTask) {
  if (t.reused_v0) return "v0와 동일(재사용)";
  if (t.diff_ci[0] > 0) return "향상";
  if (t.diff_ci[1] < 0) return "악화";
  return "구분 안 됨";
}
const verdictClass = (t: LadderTask) => (verdict(t) === "향상" ? "up" : verdict(t) === "악화" ? "down" : "");

function ExampleTable({ task, list, ver }: { task: LadderTask; list: Example[]; ver: string }) {
  if (!list.length) return <p className="muted small">없음</p>;
  const cls = task.id === "classify";
  return (
    <div className="scroll">
      <table className="table">
        <thead>
          <tr>
            <th className="l">이슈</th>
            <th className="l">정답</th>
            <th className="l">v0</th>
            <th className="l">{ver}</th>
            {cls ? null : <th className="l">앞 단계에서 받은 값</th>}
          </tr>
        </thead>
        <tbody>
          {list.map((x) => (
            <tr key={x.idx}>
              <td className="l wrap">
                #{x.idx} {x.title}
                {x.synthetic ? " (합성)" : ""}
              </td>
              <td className="l">{x.gold}</td>
              <td className="l">{x.v0}</td>
              <td className="l">{x.new}</td>
              {cls ? null : <td className="l">{x.upstream}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TaskPanel({ t, ver }: { t: LadderTask; ver: string }) {
  const a = t.cost_v0;
  const b = t.cost_new;
  const perf: [string, string, string][] = [
    ["1,000건 비용 (정가 환산)", usd(a.usd_per_1k), usd(b.usd_per_1k)],
    ["비용지수", won(a.cost_idx), won(b.cost_idx)],
    ["입력 / 출력 토큰", `${won(a.in_tok)} / ${won(a.out_tok)}`, `${won(b.in_tok)} / ${won(b.out_tok)}`],
    ["응답 시간 p50", sec(a.latency_p50), sec(b.latency_p50)],
    ["응답 시간 p95", sec(a.latency_p95), sec(b.latency_p95)],
    ["응답 시간 평균", sec(a.latency), sec(b.latency)],
  ];
  return (
    <>
      <section className="card">
        <h2 className="card-title">{t.title}: 정확도</h2>
        <div className="scroll">
          <table className="table res-table">
            <thead>
              <tr>
                <th className="l">지표</th>
                <th className="n">v0</th>
                <th className="n">{ver}</th>
                <th className="n">차이</th>
                <th className="n">합성 제외 178건 (v0 → {ver})</th>
              </tr>
            </thead>
            <tbody>
              {COLS[t.id].map((k) => (
                <tr key={k}>
                  <td className="l">{NAMES[k]}</td>
                  <td className="n">{val(k, t.v0[k])}</td>
                  <td className="n">{val(k, t.new[k])}</td>
                  <td className="n">{t.v0[k] == null || t.new[k] == null ? "–" : delta(k, (t.new[k] as number) - (t.v0[k] as number))}</td>
                  <td className="n">
                    {val(k, t.v0_real[k])} → {val(k, t.new_real[k])}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {t.reused_v0 ? (
          <p className="res-note">분류는 앞 단계가 없어 v0와 같다. v0 응답을 그대로 사용했다.</p>
        ) : (
          <p className="res-note">
            대표 지표 {NAMES[t.primary]}의 차이 {delta(t.primary, t.diff)}, 짝지은 95% 구간 {delta(t.primary, t.diff_ci[0])} ~{" "}
            {delta(t.primary, t.diff_ci[1])} → <span className={`res-verdict ${verdictClass(t)}`}>{verdict(t)}</span>. 답이 바뀐 문항{" "}
            {t.changed_pred}건, 고친 문항 {t.fixed.length}건, 새 오답 {t.broken.length}건, 오류 {t.errors}건.
          </p>
        )}
        <h3 className="res-h3">비용과 속도 (이 단계만)</h3>
        <div className="scroll">
          <table className="table res-table">
            <thead>
              <tr>
                <th className="l">지표</th>
                <th className="n">v0</th>
                <th className="n">{ver}</th>
              </tr>
            </thead>
            <tbody>
              {perf.map(([k, x, y]) => (
                <tr key={k}>
                  <td className="l">{k}</td>
                  <td className="n">{x}</td>
                  <td className="n">{y}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {t.matrices_v0.map((m, i) => (
        <section className="card" key={m.name}>
          <div className="res-two">
            <CellMatrixView m={{ ...m, name: `v0 ${m.name}` }} />
            <CellMatrixView m={{ ...t.matrices_new[i], name: `${ver} ${t.matrices_new[i].name}` }} />
          </div>
        </section>
      ))}

      {t.reused_v0 ? null : (
        <section className="card">
          <h2 className="card-title">{ver}에서 고친 문항 ({t.fixed.length})</h2>
          <ExampleTable task={t} list={t.fixed} ver={ver} />
          <h3 className="res-h3">{ver}에서 새로 틀린 문항 ({t.broken.length})</h3>
          <ExampleTable task={t} list={t.broken} ver={ver} />
        </section>
      )}

      <section className="card">
        <h2 className="card-title">시스템 프롬프트</h2>
        <details className="res-details">
          <summary>v0</summary>
          <pre className="res-pre">{t.system_v0}</pre>
        </details>
        <details className="res-details" open>
          <summary>{ver}</summary>
          <pre className="res-pre">{t.system_new}</pre>
        </details>
      </section>
    </>
  );
}

interface ChangeItem {
  version: string;
  parent: string | null;
  change: string;
  evaluated: boolean;
  diffs: Record<string, string>;
}

const CHANGE_TASKS: Record<string, string> = { classify: "분류", extract: "추출", score: "점수" };

function DiffView({ text }: { text: string }) {
  return (
    <pre className="res-pre res-diff-pre">
      {text.split("\n").map((ln, i) => {
        const cls = ln.startsWith("@@")
          ? "dl-hunk"
          : ln.startsWith("+++") || ln.startsWith("---")
            ? "dl-head"
            : ln.startsWith("+")
              ? "dl-add"
              : ln.startsWith("-")
                ? "dl-del"
                : "";
        return (
          <span key={i} className={cls}>
            {ln}
            {"\n"}
          </span>
        );
      })}
    </pre>
  );
}

function ChangeHistory({ items, ver }: { items: ChangeItem[]; ver: string }) {
  const cur = items.find((i) => i.version === ver);
  return (
    <section className="card">
      <h2 className="card-title">버전별 변경 내역</h2>
      <p className="muted small">각 버전이 부모 버전에서 무엇을 바꿨는지 보여 줍니다. 프롬프트 차이는 과제별로 펼쳐서 봅니다.</p>
      <ol className="res-history">
        {items.map((it) => (
          <li key={it.version} className={it.version === ver ? "is-current" : ""}>
            <span className="res-ver">{it.version}</span>
            <span className="res-history-text">{it.change}</span>
            <span className="muted small">
              {it.parent ? `부모 ${it.parent}` : "기준선"}
              {it.evaluated ? "" : ", 아직 평가 전"}
            </span>
          </li>
        ))}
      </ol>
      {cur && cur.parent ? (
        <div className="res-block">
          <h3 className="res-h3">
            {cur.parent}에서 {cur.version}로 바뀐 프롬프트
          </h3>
          {Object.keys(CHANGE_TASKS).map((t) => {
            const text = cur.diffs[t] ?? "(변경 없음)";
            const changed = text !== "(변경 없음)";
            return (
              <details className="res-details" key={t} open={changed}>
                <summary>
                  {CHANGE_TASKS[t]}: {changed ? "변경 있음" : "변경 없음"}
                </summary>
                {changed ? (
                  <DiffView text={text} />
                ) : (
                  <p className="muted small">이 과제의 프롬프트는 부모 버전과 같습니다.</p>
                )}
              </details>
            );
          })}
        </div>
      ) : null}
    </section>
  );
}

export default function LadderPage() {
  const versions = useJson<{ items: { version: string; change: string }[]; default: string }>("/api/results/versions");
  const [pick, setPick] = useState<string | null>(null);
  const ver = pick ?? versions.data?.default ?? "v1";
  const { data: d, error } = useJson<LadderData>(`/api/results/ladder?version=${ver}`);
  const [sel, setSel] = useState<string | null>(null);
  const changesData = useJson<{ items: ChangeItem[] }>("/api/results/changes");

  if (error) return <section className="card"><p className="error" role="alert">{error}</p></section>;
  if (!d) return <section className="card" aria-busy="true"><p className="muted">불러오는 중…</p></section>;
  if (d.error) return <section className="card"><p className="error" role="alert">{d.error}</p></section>;

  const current = d.tasks.find((t) => t.id === sel) ?? d.tasks.find((t) => t.id === "extract") ?? d.tasks[0];
  const flow = (name: string, c: Cost) => (
    <tr>
      <td className="l" colSpan={7}>{name}</td>
      <td className="n">{usd(c.usd_per_1k)}</td>
      <td className="n">{sec(c.latency_p50)}</td>
      <td className="n">{sec(c.latency_p95)}</td>
    </tr>
  );

  return (
    <div className="stack-xl">
      <header className="res-head">
        <p className="muted small">평가 결과</p>
        <h1 className="page-title">버전 비교: v0 (기법 없음) 대 {d.version}</h1>
        <div className="res-meta">
          <span>
            모델 <b>{d.model}</b>
          </span>
          <span>
            골든셋 <b>{d.n}건</b>(합성 보안 22건 포함)
          </span>
          <span>
            {d.version} 변경 <b>{d.change}</b>
          </span>
          <span>각 1회 실행, 동시 8건</span>
          <span>
            정답 버전 <b>{d.gold_version}</b>
          </span>
        </div>
      </header>

      {changesData.data ? <ChangeHistory items={changesData.data.items} ver={ver} /> : null}

      <div className="segmented" role="group" aria-label="평가 버전 선택">
        {(versions.data?.items ?? [{ version: ver, change: "" }]).map((v) => (
          <button key={v.version} type="button" className="seg" aria-pressed={ver === v.version} onClick={() => setPick(v.version)} title={v.change}>
            {v.version}
          </button>
        ))}
      </div>

      <section className="card">
        <h2 className="card-title">성능 요약: 정확도 · 비용 · 속도</h2>
        <div className="scroll">
          <table className="table res-table">
            <thead>
              <tr>
                <th className="l">과제</th>
                <th className="l">대표 정확도 지표</th>
                <th className="n">v0 1차</th>
                <th className="n">v0 2차 (변경 없음)</th>
                <th className="n">{ver}</th>
                <th className="n">{ver} - v0 1차 [95% 구간]</th>
                <th className="l">판정</th>
                <th className="n">1,000건 비용</th>
                <th className="n">p50</th>
                <th className="n">p95</th>
              </tr>
            </thead>
            <tbody>
              {d.tasks.map((t) => (
                <tr key={t.id}>
                  <td className="l">{t.title}</td>
                  <td className="l">{NAMES[t.primary]}</td>
                  <td className="n">{val(t.primary, t.v0[t.primary])}</td>
                  <td className="n">{t.repeat ? val(t.primary, t.repeat.value) : "–"}</td>
                  <td className="n">{val(t.primary, t.new[t.primary])}</td>
                  <td className="n">
                    {t.reused_v0
                      ? "–"
                      : `${delta(t.primary, t.diff)} [${delta(t.primary, t.diff_ci[0])}, ${delta(t.primary, t.diff_ci[1])}]`}
                  </td>
                  <td className={`l res-verdict ${verdictClass(t)}`}>{verdict(t)}</td>
                  <td className="n">{usd(t.cost_new.usd_per_1k)}</td>
                  <td className="n">{sec(t.cost_new.latency_p50)}</td>
                  <td className="n">{sec(t.cost_new.latency_p95)}</td>
                </tr>
              ))}
              {flow(`${d.version} 순차 체이닝 (세 단계 합)`, d.flow_new)}
              {flow("v0를 병렬로 실행했다고 가정한 추정", d.flow_v0)}
            </tbody>
          </table>
        </div>
        <p className="res-note">
          과제 행의 비용과 속도는 {d.version}의 그 단계만의 값이다. 속도 상한은 전체 흐름 p95 {d.speed_cap_p95_sec}초이고 {d.version}은 {sec(d.flow_new.latency_p95)}로{" "}
          {d.speed_cap_met ? "충족" : "초과"}. 전체 흐름 시간은 문항마다 세 단계의 시간을 더한 값이며 분류 시간은 v0 실행의 측정값이다. v0 병렬
          값은 따로 실행한 세 호출 중 가장 긴 시간을 쓴 추정이고 실제 병렬 실행 측정이 아니다. 비용은 정가 환산이며 실제 청구액이 아니다.
        </p>
      </section>

      {d.tasks.some((t) => t.repeat) ? (
        <section className="card">
          <h2 className="card-title">반복 실행 변동: 프롬프트를 바꾸지 않고 v0를 두 번 실행</h2>
          <div className="scroll">
            <table className="table res-table">
              <thead>
                <tr>
                  <th className="l">과제</th>
                  <th className="n">답이 바뀐 문항 (v0 1차 → 2차)</th>
                  <th className="n">대표 지표 차이 [95% 구간]</th>
                  <th className="n">답이 바뀐 문항 (v0 1차 → {d.version})</th>
                </tr>
              </thead>
              <tbody>
                {d.tasks.map((t) =>
                  t.repeat ? (
                    <tr key={t.id}>
                      <td className="l">{t.title}</td>
                      <td className="n">{t.repeat.changed_pred}</td>
                      <td className="n">
                        {delta(t.primary, t.repeat.diff)} [{delta(t.primary, t.repeat.diff_ci[0])}, {delta(t.primary, t.repeat.diff_ci[1])}]
                      </td>
                      <td className="n">{t.reused_v0 ? "– (재사용)" : t.changed_pred}</td>
                    </tr>
                  ) : null,
                )}
              </tbody>
            </table>
          </div>
          <p className="res-note">
            95% 구간은 문항을 바꿔 뽑을 때의 흔들림만 반영하고, 다시 실행할 때의 변동은 반영하지 않는다. 구간이 0을 벗어나도 그것만으로
            프롬프트 변경의 효과라고 할 수 없다. 요약 표의 판정도 이 한계를 가진다.
          </p>
        </section>
      ) : null}

      <div>
        <div className="segmented" role="group" aria-label="과제 선택">
          {d.tasks.map((t) => (
            <button key={t.id} type="button" className="seg" aria-pressed={current.id === t.id} onClick={() => setSel(t.id)}>
              {t.title}
            </button>
          ))}
        </div>
      </div>

      <TaskPanel t={current} ver={d.version} />
    </div>
  );
}
