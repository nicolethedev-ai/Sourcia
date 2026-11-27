import sys

from app.db import get_conn

ALLOWED_PREFIXES = ("select", "with", "explain", "show")


def is_read_only(sql: str) -> bool:
    body = sql.strip().rstrip(";").strip()
    return bool(body) and body.lower().startswith(ALLOWED_PREFIXES) and ";" not in body


def main():
    sql = " ".join(sys.argv[1:]).strip()
    if not is_read_only(sql):
        sys.exit("Chỉ cho phép một câu lệnh SELECT / WITH / EXPLAIN / SHOW.")
    with get_conn() as conn:
        conn.read_only = True      # lớp bảo vệ thứ hai: DB từ chối mọi thao tác ghi
        for row in conn.execute(sql).fetchall():
            print(dict(row))


if __name__ == "__main__":
    main()