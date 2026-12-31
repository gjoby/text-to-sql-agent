"""A small, seeded dataset with the real TLC column names, for tests only.

It is NOT the real August 2024 data. It lets the guard, the tools, the graph and
the grader be tested anywhere, with no download and no API key.
"""
import random
from datetime import datetime, timedelta
from pathlib import Path

ZONES = [
    (1, "EWR", "Newark Airport", "EWR"), (132, "Queens", "JFK Airport", "Airports"),
    (138, "Queens", "LaGuardia Airport", "Airports"), (161, "Manhattan", "Midtown Center", "Yellow Zone"),
    (162, "Manhattan", "Midtown East", "Yellow Zone"), (186, "Manhattan", "Penn Station/Madison Sq West", "Yellow Zone"),
    (230, "Manhattan", "Times Sq/Theatre District", "Yellow Zone"), (236, "Manhattan", "Upper East Side North", "Yellow Zone"),
    (237, "Manhattan", "Upper East Side South", "Yellow Zone"), (61, "Brooklyn", "Crown Heights North", "Boro Zone"),
    (181, "Brooklyn", "Park Slope", "Boro Zone"), (7, "Queens", "Astoria", "Boro Zone"),
]
WEIGHTS = [1, 6, 5, 9, 8, 7, 10, 6, 7, 2, 2, 3]


def build(wh, n=6000, seed=42):
    root = Path(__file__).resolve().parent.parent
    sql = "\n".join(l for l in (root / "sql" / "01_tables.sql").read_text().splitlines() if not l.strip().startswith("--"))
    for stmt in sql.split(";"):
        if stmt.strip():
            wh.execute(stmt)
    wh.execute("TRUNCATE TABLE nyc_taxi.trips")
    wh.execute("TRUNCATE TABLE nyc_taxi.zones")
    wh.execute("INSERT INTO nyc_taxi.zones VALUES " + ",".join(
        "({},'{}','{}','{}')".format(i, b, z.replace("'", "''"), s) for i, b, z, s in ZONES))
    rnd = random.Random(seed)
    ids = [z[0] for z in ZONES]
    start = datetime(2024, 8, 1)
    rows = []
    for _ in range(n):
        pu = start + timedelta(seconds=rnd.randrange(31 * 86400))
        dur = timedelta(minutes=rnd.randint(3, 60))
        dist = round(rnd.uniform(0.3, 18.0), 2)
        fare = round(3 + dist * 2.8, 2)
        pay = rnd.choices([1, 2, 3, 4], [70, 25, 3, 2])[0]
        tip = round(fare * rnd.choice([0, 0.15, 0.2, 0.25]), 2) if pay == 1 else 0.0
        tolls = rnd.choice([0.0, 0.0, 0.0, 6.94])
        extra, mta, imp, cong = 1.0, 0.5, 1.0, 2.5
        total = round(fare + tip + tolls + extra + mta + imp + cong, 2)
        pc = rnd.choices(["NULL", "1", "2", "3", "5"], [3, 70, 15, 7, 5])[0]
        pul = rnd.choices(ids, WEIGHTS)[0]
        dol = rnd.choices(ids, WEIGHTS)[0]
        rows.append(
            f"(2,'{pu:%Y-%m-%d %H:%M:%S}','{pu + dur:%Y-%m-%d %H:%M:%S}',{pc},{dist},1,'N',{pul},{dol},{pay},"
            f"{fare},{extra},{mta},{tip},{tolls},{imp},{total},{cong},0)"
        )
    for i in range(0, len(rows), 2000):
        wh.execute("INSERT INTO nyc_taxi.trips VALUES " + ",".join(rows[i:i + 2000]))


if __name__ == "__main__":
    import os
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from taxi_sql_agent.warehouse import ChdbWarehouse

    w = ChdbWarehouse(path=os.environ.get("CHDB_PATH", "./.chdb-fixture"))
    build(w)
    print(w.query("SELECT count() FROM nyc_taxi.trips").rows[0][0], "fixture trips (synthetic, for tests)")
