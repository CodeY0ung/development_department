import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, IssueSample } from "../api";

const MAX_BODY = 8000;

export default function InquiryPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [sample, setSample] = useState<IssueSample | null>(null);
  const [filling, setFilling] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function autofill() {
    setError(null);
    setFilling(true);
    try {
      const s = await api.sample();
      setTitle(s.title);
      setBody(s.body);
      setSample(s);
    } catch (e) {
      setSample(null);
      setError(e instanceof ApiError ? e.message : "자동 채움에 실패했습니다.");
    } finally {
      setFilling(false);
    }
  }

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!body.trim()) {
      setError("문의 내용을 입력해 주세요.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const { public_id } = await api.createInquiry(title.trim(), body.trim());
      navigate(`/inquiries/${public_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "문의를 보내지 못했습니다.");
    } finally {
      setSubmitting(false);
    }
  }

  const remaining = MAX_BODY - body.length;

  return (
    <div className="stack-xl">
      <section className="hero" aria-labelledby="hero-title">
        <h1 id="hero-title">문의를 적으면, 분류부터 답변 초안까지 자동으로.</h1>
        <p className="lead">
          제목과 내용을 영어 또는 한국어로 적어 보내세요. 분류, 증상 추출, 정보 완성도 점수를 거쳐 비슷한 과거 이슈를 찾고 답변 초안을 만듭니다.
        </p>
      </section>

      <form className="card compose" onSubmit={submit} noValidate>
        <div className="compose-head">
          <div>
            <h2 className="card-title">새 문의</h2>
            <p className="muted small">실제 GitHub 이슈를 가져와 시험해 볼 수도 있습니다.</p>
          </div>
          <button type="button" className="btn btn-ghost" onClick={autofill} disabled={filling || submitting}>
            {filling ? <span className="spinner" aria-hidden="true" /> : null}
            {filling ? "가져오는 중" : "자동 채움"}
          </button>
        </div>

        {sample ? (
          <p className={`source-note ${sample.source === "saved_sample" ? "warn" : ""}`} role="status">
            {sample.source === "github" ? (
              <>
                GitHub 이슈 #{sample.number}을 가져왔습니다.{" "}
                {sample.url ? (
                  <a href={sample.url} target="_blank" rel="noopener noreferrer">
                    원문 보기
                  </a>
                ) : null}
              </>
            ) : (
              "GitHub에 연결하지 못해 저장된 샘플을 채웠습니다."
            )}
          </p>
        ) : null}

        <label className="field">
          <span className="field-label">제목 <span className="muted">(선택)</span></span>
          <input
            type="text"
            value={title}
            maxLength={200}
            placeholder="예: Terminal crashes after resizing the split pane"
            onChange={(e) => setTitle(e.target.value)}
            disabled={submitting}
          />
        </label>

        <label className="field">
          <span className="field-label">내용 <span className="required" aria-hidden="true">*</span></span>
          <textarea
            value={body}
            rows={10}
            placeholder="재현 절차, 기대한 동작과 실제 동작, 환경(OS와 VS Code 버전), 오류 문구를 적어 주세요."
            onChange={(e) => setBody(e.target.value.slice(0, MAX_BODY))}
            aria-describedby="body-count"
            aria-invalid={error === "문의 내용을 입력해 주세요." ? true : undefined}
            disabled={submitting}
          />
          <span id="body-count" className={`counter ${remaining < 200 ? "near" : ""}`}>
            {body.length.toLocaleString("ko-KR")} / {MAX_BODY.toLocaleString("ko-KR")}자
          </span>
        </label>

        {error ? (
          <p className="error" role="alert">
            {error}
          </p>
        ) : null}

        <div className="actions">
          <p className="muted small">답변은 자동으로 만든 초안입니다. 원인이나 수정 일정은 확인되지 않은 내용을 쓰지 않습니다.</p>
          <button type="submit" className="btn btn-primary" disabled={submitting || !body.trim()}>
            {submitting ? <span className="spinner" aria-hidden="true" /> : null}
            {submitting ? "접수하는 중" : "문의 보내기"}
          </button>
        </div>
      </form>
    </div>
  );
}
