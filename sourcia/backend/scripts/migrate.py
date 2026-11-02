from pathlib import Path

from app.db import get_conn

# MIGRATIONS = Path(__file__).resolve().parents[2] / "db" / "migrations"
MIGRATIONS = Path(__file__).resolve().parents[1] / "db" / "migrations"

def main():
    with get_conn() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " version text PRIMARY KEY,"
            " applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {r["version"] for r in conn.execute("SELECT version FROM schema_migrations")}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.name in done:
                continue
            print("Áp dụng:", f.name)
            conn.execute(f.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (f.name,))
    print("Xong.")


if __name__ == "__main__":
    main()