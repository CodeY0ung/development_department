import { FormEvent, useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError, api, type Me } from "../api";
import { useAuth } from "../auth/AuthContext";

function Shell({ title, children, footer }: { title: string; children: React.ReactNode; footer: React.ReactNode }) {
  return (
    <div className="auth-wrap">
      <section className="card auth-card">
        <h1 className="page-title">{title}</h1>
        {children}
        <p className="muted small auth-foot">{footer}</p>
      </section>
    </div>
  );
}

const ROLE_LABEL: Record<Me["role"], string> = { user: "문의자", team: "개발팀", fde: "FDE", admin: "관리자" };

export function LoginPage() {
  const { login, devLogin } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [devRoles, setDevRoles] = useState<Me["role"][]>([]);
  useEffect(() => {
    api.devRoles().then((r) => setDevRoles(r.items)).catch(() => setDevRoles([]));
  }, []);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const next = (loc.state as { from?: string } | null)?.from ?? "/";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      nav(next, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "로그인하지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell title="로그인" footer={<>계정이 없으신가요? <Link to="/register">가입하기</Link></>}>
      <form className="stack-form" onSubmit={submit}>
        <label className="field">
          <span className="field-label">이메일</span>
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label className="field">
          <span className="field-label">비밀번호</span>
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        {error ? <p className="error" role="alert">{error}</p> : null}
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "확인 중" : "로그인"}</button>
      </form>
      {devRoles.length > 0 ? (
        <section className="dev-login" aria-label="개발용 빠른 로그인">
          <p className="muted small">개발용 빠른 로그인 (DEV_LOGIN=1일 때만 보입니다)</p>
          <div className="dev-login-row">
            {devRoles.map((r) => (
              <button
                key={r}
                type="button"
                className="btn btn-ghost btn-small"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  setError(null);
                  try {
                    await devLogin(r);
                    nav(next, { replace: true });
                  } catch (err) {
                    setError(err instanceof ApiError ? err.message : "개발용 로그인에 실패했습니다.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                {ROLE_LABEL[r]} 로그인
              </button>
            ))}
          </div>
        </section>
      ) : null}
    </Shell>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [nickname, setNickname] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register(email.trim(), password, nickname.trim());
      nav("/", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "가입하지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell title="가입" footer={<>이미 계정이 있으신가요? <Link to="/login">로그인</Link></>}>
      <form className="stack-form" onSubmit={submit}>
        <label className="field">
          <span className="field-label">이메일</span>
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label className="field">
          <span className="field-label">닉네임 <span className="muted">(게시판에 보이는 이름)</span></span>
          <input type="text" maxLength={40} value={nickname} onChange={(e) => setNickname(e.target.value)} required />
        </label>
        <label className="field">
          <span className="field-label">비밀번호 <span className="muted">(8자 이상)</span></span>
          <input type="password" autoComplete="new-password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        {error ? <p className="error" role="alert">{error}</p> : null}
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "가입하는 중" : "가입하기"}</button>
      </form>
    </Shell>
  );
}

export function NeedLogin({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <section className="card" aria-busy="true"><p className="muted">확인하는 중…</p></section>;
  if (!user) {
    return (
      <section className="card">
        <h1 className="page-title">로그인이 필요합니다</h1>
        <p className="muted">문의를 보내고 내 문의를 보려면 로그인하세요.</p>
        <p><Link className="btn btn-primary" to="/login" state={{ from: loc.pathname }}>로그인</Link> <Link to="/register">가입하기</Link></p>
      </section>
    );
  }
  return <>{children}</>;
}

export function NeedRole({ min, children }: { min: "team" | "fde" | "admin"; children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <section className="card" aria-busy="true"><p className="muted">확인하는 중…</p></section>;
  const rank = { user: 1, team: 2, fde: 3, admin: 4 } as const;
  if (!user) return <NeedLogin>{null}</NeedLogin>;
  if (rank[user.role] < rank[min]) {
    return (
      <section className="card">
        <h1 className="page-title">권한이 없습니다</h1>
        <p className="muted">{min === "admin" ? "관리자만" : min === "fde" ? "FDE 이상만" : "개발팀 이상만"} 볼 수 있는 화면입니다. 권한이 필요하면 관리자에게 요청하세요.</p>
      </section>
    );
  }
  return <>{children}</>;
}
