import sys
import time

from app.db import get_conn

DIM = 512
QUERIES = 20
K = 10


def timed(fn):
    start = time.perf_counter()
    result = fn()
    return result, (time.perf_counter() - start) * 1000


def top_ids(conn, qvec: str) -> list[int]:
    rows = conn.execute(
        "SELECT id FROM bench_vectors ORDER BY embedding <=> %s::vector LIMIT %s", (qvec, K)
    ).fetchall()
    return [r["id"] for r in rows]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    keep = "--keep" in sys.argv
    with get_conn() as conn:
        conn.execute("DROP TABLE IF EXISTS bench_vectors")
        conn.execute(f"CREATE TABLE bench_vectors (id int PRIMARY KEY, embedding vector({DIM}))")
        _, ms = timed(lambda: conn.execute(
            f"INSERT INTO bench_vectors SELECT g, "
            f"ARRAY(SELECT random() - 0.5 + 0 * g FROM generate_series(1, {DIM}))::vector({DIM}) "
            f"FROM generate_series(1, %s) g", (n,)))
        print(f"Sinh {n} vector ngẫu nhiên: {ms / 1000:.1f}s")
        conn.execute("ANALYZE bench_vectors")

        queries = [r["embedding"] for r in conn.execute(
            "SELECT embedding FROM bench_vectors ORDER BY random() LIMIT %s", (QUERIES,)).fetchall()]

        # Quét chính xác: tắt chỉ mục
        conn.execute("SET enable_indexscan = off")
        exact, exact_ms = [], 0.0
        for q in queries:
            ids, ms = timed(lambda: top_ids(conn, q))
            exact.append(ids)
            exact_ms += ms
        conn.execute("SET enable_indexscan = on")

        conn.execute("SET maintenance_work_mem = '512MB'")
        _, build_ms = timed(lambda: conn.execute(
            "CREATE INDEX idx_bench_hnsw ON bench_vectors USING hnsw (embedding vector_cosine_ops) "
            "WITH (m = 16, ef_construction = 64)"))
        size_mb = conn.execute("SELECT pg_relation_size('idx_bench_hnsw') / 1048576.0 AS mb").fetchone()["mb"]

        plan = conn.execute("EXPLAIN SELECT id FROM bench_vectors ORDER BY embedding <=> %s::vector LIMIT 10",
                            (queries[0],)).fetchall()
        print("Kế hoạch truy vấn:", " | ".join(r["QUERY PLAN"].strip() for r in plan[:3]))

        print(f"\nN={n}  Dựng chỉ mục: {build_ms / 1000:.1f}s  Kích thước chỉ mục: {size_mb:.0f} MB")
        print(f"Quét chính xác: {exact_ms / QUERIES:.1f} ms/truy vấn\n")
        print(f"{'ef_search':>10} {'ms/truy vấn':>12} {'recall@10':>10}")
        for ef in (10, 40, 100, 200):
            conn.execute(f"SET hnsw.ef_search = {ef}")
            approx_ms, recall = 0.0, 0.0
            for q, truth in zip(queries, exact):
                ids, ms = timed(lambda: top_ids(conn, q))
                approx_ms += ms
                recall += len(set(ids) & set(truth)) / K
            print(f"{ef:>10} {approx_ms / QUERIES:>12.1f} {recall / QUERIES:>10.2f}")

        if not keep:
            conn.execute("DROP TABLE bench_vectors")


if __name__ == "__main__":
    main()