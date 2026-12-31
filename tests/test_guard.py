import pytest

from taxi_sql_agent import guard
from taxi_sql_agent.warehouse import run_readonly

OK = [
    "SELECT count() FROM trips",
    "with t as (select 1 as x) select x from t",
    "SELECT replace(Zone, ' ', '_') FROM zones",
    "SELECT 'drop table x' AS note",           # forbidden words inside a string are fine
    "SELECT 1; ",
]
BAD = [
    "DROP TABLE trips",
    "SELECT 1; DROP TABLE trips",
    "INSERT INTO trips SELECT * FROM trips",
    "SELECT * FROM url('http://example.com/x.csv', 'CSV')",
    "SELECT * FROM s3('https://bucket/x.parquet')",
    "SELECT 1 SETTINGS readonly=0",
    "/* hi */ ALTER TABLE trips DELETE WHERE 1",
    "SELECT * FROM trips INTO OUTFILE '/tmp/x'",
    "",
]


@pytest.mark.parametrize("sql", OK)
def test_allows_reads(sql):
    guard.check(sql)


@pytest.mark.parametrize("sql", BAD)
def test_refuses(sql):
    with pytest.raises(guard.UnsafeSQL):
        guard.check(sql)


def test_engine_is_read_only_too(wh):
    # even if the guard missed a table function, readonly=1 in the wrapper stops it at the engine
    with pytest.raises(Exception, match="(?i)readonly"):
        wh.query("SELECT * FROM (SELECT * FROM url('http://localhost:9/x.csv', 'CSV', 'a Int32')) "
                 "LIMIT 1 SETTINGS readonly=1")


def test_row_cap(wh):
    res = run_readonly(wh, "SELECT * FROM trips", max_rows=10)
    assert len(res.rows) == 10 and res.truncated
