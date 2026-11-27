from scripts.sql import is_read_only


def test_select_is_allowed():
    assert is_read_only("SELECT COUNT(*) FROM candidates;")
    assert is_read_only("  with x as (select 1) select * from x")


def test_writes_are_rejected():
    for sql in ("DELETE FROM candidates", "DROP TABLE jobs", "UPDATE jobs SET status='x'",
                "TRUNCATE candidates", ""):
        assert not is_read_only(sql)


def test_multiple_statements_are_rejected():
    assert not is_read_only("SELECT 1; DROP TABLE jobs")