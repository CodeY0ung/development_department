import { useEffect, useState } from "react";
import { api, ApiError, Me } from "../api";
import { useAuth } from "../auth/AuthContext";

export default function AdminPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<Me[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setItems((await api.users()).items);
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "사용자 목록을 불러오지 못했습니다.");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function change(u: Me, role: Me["role"]) {
    try {
      await api.setRole(u.id, role);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "권한을 바꾸지 못했습니다.");
    }
  }

  return (
    <div className="stack-xl">
      <section>
        <h1 className="page-title">사용자 권한</h1>
        <p className="muted small">문의자(user), 팀원(team), 관리자(admin)를 정합니다. 자신의 관리자 권한은 내릴 수 없습니다.</p>
      </section>
      {error ? <p className="error" role="alert">{error}</p> : null}
      <section className="card">
        {items === null ? (
          <p className="muted">불러오는 중…</p>
        ) : (
          <div className="scroll">
            <table className="table">
              <thead>
                <tr>
                  <th className="l">이메일</th>
                  <th className="l">닉네임</th>
                  <th className="l">권한</th>
                  <th className="l">변경</th>
                </tr>
              </thead>
              <tbody>
                {items.map((u) => (
                  <tr key={u.id}>
                    <td className="l">{u.email}</td>
                    <td className="l">{u.nickname}</td>
                    <td className="l"><span className="chip">{u.role}</span></td>
                    <td className="l">
                      <select
                        aria-label={`${u.email} 권한`}
                        value={u.role}
                        disabled={u.id === user?.id}
                        onChange={(e) => change(u, e.target.value as Me["role"])}
                      >
                        <option value="user">user</option>
                        <option value="team">team</option>
                        <option value="fde">fde</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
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
