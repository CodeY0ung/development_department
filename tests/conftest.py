"""테스트 준비: 별도 데이터베이스(triage_test)를 만들고 테이블을 새로 만든다. 개발 데이터베이스(triage)는 건드리지 않는다."""
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

TEST_DB = "triage_test"
_pw = os.environ["POSTGRES_PASSWORD"]
_admin = f"postgresql://triage:{_pw}@127.0.0.1:5432/triage"
with psycopg.connect(_admin, autocommit=True) as c:
    if not c.execute("select 1 from pg_database where datname = %s", (TEST_DB,)).fetchone():
        c.execute(f"create database {TEST_DB}")
os.environ["DATABASE_URL"] = f"postgresql+psycopg://triage:{_pw}@127.0.0.1:5432/{TEST_DB}"
# 테스트는 실제 Slack 채널에 보내지 않는다. 필요한 테스트는 send_slack을 직접 바꿔 확인한다.
os.environ["SLACK_WEBHOOK_URL"] = ""

import pytest  # noqa: E402

from service.db.models import Base  # noqa: E402
from service.db.session import engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def fresh_schema():
    eng = engine()
    with eng.begin() as conn:
        conn.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield
