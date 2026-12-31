-- Load August 2024 straight from NYC TLC's public files into ClickHouse (server or Cloud).
-- Run as an admin user, after 01_tables.sql. Takes about a minute on ClickHouse Cloud.
-- Source: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

INSERT INTO nyc_taxi.trips
SELECT *
FROM url('https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-08.parquet', 'Parquet');

INSERT INTO nyc_taxi.zones
SELECT LocationID, Borough, Zone, service_zone
FROM url('https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv', 'CSVWithNames');

-- Check the row count (the earlier build of this agent counted 2,979,183 rows).
SELECT count() FROM nyc_taxi.trips;
