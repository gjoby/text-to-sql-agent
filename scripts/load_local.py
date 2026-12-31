"""Load the TLC files you downloaded into a local chdb database.

    python -m scripts.load_local yellow_tripdata_2024-08.parquet taxi_zone_lookup.csv

Download both from https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
"""
import sys
from pathlib import Path

from taxi_sql_agent.warehouse import ChdbWarehouse

ROOT = Path(__file__).resolve().parent.parent


def main(trips: str, zones: str) -> None:
    wh = ChdbWarehouse()
    sql = "\n".join(l for l in (ROOT / "sql" / "01_tables.sql").read_text().splitlines() if not l.strip().startswith("--"))
    for stmt in sql.split(";"):
        if stmt.strip():
            wh.execute(stmt)
    wh.execute("TRUNCATE TABLE nyc_taxi.trips")
    wh.execute("TRUNCATE TABLE nyc_taxi.zones")
    wh.execute(f"INSERT INTO nyc_taxi.trips SELECT * FROM file('{Path(trips).resolve()}', 'Parquet')")
    wh.execute("INSERT INTO nyc_taxi.zones SELECT LocationID, Borough, Zone, service_zone "
               f"FROM file('{Path(zones).resolve()}', 'CSVWithNames')")
    print(wh.query("SELECT count() FROM nyc_taxi.trips").rows[0][0], "trips loaded")


if __name__ == "__main__":
    main(*sys.argv[1:3])
