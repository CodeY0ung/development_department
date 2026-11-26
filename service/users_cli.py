"""사용자 권한 설정 명령. 가입한 뒤 한 번 실행해 관리자나 팀원으로 올린다.

사용법:
  python -m service.users_cli promote <이메일> <user|team|fde|admin>
  python -m service.users_cli list
"""
import sys

from sqlalchemy import select

from service.db.models import User
from service.db.session import get_session


def main(argv: list[str]) -> int:
    if argv[:1] == ["list"]:
        with get_session() as s:
            for u in s.scalars(select(User).where(User.role != "system").order_by(User.id)).all():
                print(f"{u.id}\t{u.role}\t{u.email}\t{u.nickname}")
        return 0
    if len(argv) == 3 and argv[0] == "promote" and argv[2] in ("user", "team", "fde", "admin"):
        with get_session() as s:
            u = s.scalar(select(User).where(User.email == argv[1].strip().lower()))
            if u is None:
                print("해당 이메일의 사용자가 없습니다. 먼저 가입하세요.")
                return 1
            u.role = argv[2]
        print(f"{argv[1]} → {argv[2]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
