"""DB 연결. 접속 주소는 DATABASE_URL 환경 변수(또는 프로젝트 .env)에서 읽는다. 저장소에는 비밀번호를 쓰지 않는다."""
import os
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")  # 이미 설정된 환경 변수는 덮어쓰지 않는다

_engine = None
_sessions = None


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL이 없습니다. .env에 설정하세요(.env.example 참고).")
    return url


def engine():
    global _engine
    if _engine is None:
        _engine = create_engine(database_url(), pool_pre_ping=True)
    return _engine


@contextmanager
def get_session():
    """트랜잭션 하나. 정상 종료면 커밋하고, 예외가 나면 롤백한다."""
    global _sessions
    if _sessions is None:
        _sessions = sessionmaker(bind=engine(), expire_on_commit=False)
    s: Session = _sessions()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
