import { Link, Route, Routes } from "react-router-dom";
import InquiryPage from "./pages/InquiryPage";
import InquiryResultPage from "./pages/InquiryResultPage";
import ConsolePage from "./pages/ConsolePage";
import ConsoleDetailPage from "./pages/ConsoleDetailPage";
import { LoginPage, NeedLogin, NeedRole, RegisterPage } from "./pages/AuthPages";
import { BoardDetailPage, BoardPage, MyPage } from "./pages/BoardPages";
import AdminPage from "./pages/AdminPage";
import ResultsPage from "./pages/results/ResultsPage";
import V0Page from "./pages/results/V0Page";
import LadderPage from "./pages/results/LadderPage";
import RulesPage from "./pages/results/RulesPage";
import { useAuth, hasRole } from "./auth/AuthContext";

function UserBar() {
  const { user, logout } = useAuth();
  if (!user) return <Link to="/login" className="topnav-link">로그인</Link>;
  return (
    <span className="userbar">
      <span className="muted small">{user.nickname}</span>
      <button type="button" className="btn btn-ghost btn-small" onClick={() => logout()}>로그아웃</button>
    </span>
  );
}

export default function App() {
  const { user } = useAuth();
  return (
    <div className="shell">
      <header className="topbar">
        <Link to="/" className="brand" aria-label="문의 페이지로 이동">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="18" height="18">
              <path d="M8 6 2 12l6 6M16 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <span>VS Code 문의</span>
        </Link>
        <nav className="topnav" aria-label="주요 메뉴">
          <Link to="/board" className="topnav-link">게시판</Link>
          {user ? <Link to="/my" className="topnav-link">내 문의</Link> : null}
          {hasRole(user, "team") ? <Link to="/console" className="topnav-link">개발팀 콘솔</Link> : null}
          {hasRole(user, "fde") ? <Link to="/results/rules" className="topnav-link">평가 결과</Link> : null}
          {hasRole(user, "admin") ? <Link to="/admin" className="topnav-link">관리</Link> : null}
          <UserBar />
          <span className="badge" title="이 서비스는 Microsoft와 관련이 없습니다">비공식 데모</span>
        </nav>
      </header>

      <main className="main">
        <Routes>
          <Route path="/" element={<NeedLogin><InquiryPage /></NeedLogin>} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/board" element={<BoardPage />} />
          <Route path="/board/:id" element={<BoardDetailPage />} />
          <Route path="/my" element={<MyPage />} />
          <Route path="/inquiries/:publicId" element={<NeedLogin><InquiryResultPage /></NeedLogin>} />
          <Route path="/console" element={<NeedRole min="team"><ConsolePage /></NeedRole>} />
          <Route path="/console/inquiries/:id" element={<NeedRole min="team"><ConsoleDetailPage /></NeedRole>} />
          <Route path="/admin" element={<NeedRole min="admin"><AdminPage /></NeedRole>} />
          <Route path="/results" element={<NeedRole min="fde"><ResultsPage /></NeedRole>} />
          <Route path="/results/v0" element={<NeedRole min="fde"><V0Page /></NeedRole>} />
          <Route path="/results/ladder" element={<NeedRole min="fde"><LadderPage /></NeedRole>} />
          <Route path="/results/rules" element={<NeedRole min="fde"><RulesPage /></NeedRole>} />
          <Route path="*" element={<p className="notice">페이지를 찾을 수 없습니다. <Link to="/">문의 페이지로 돌아가기</Link></p>} />
        </Routes>
      </main>

      <footer className="footer">
        이 서비스는 Microsoft 및 VS Code 팀과 관련이 없습니다. 답변은 자동으로 만든 초안입니다.
      </footer>
    </div>
  );
}
