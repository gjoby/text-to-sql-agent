-- Tables for the NYC TLC yellow taxi data (schema as published by NYC TLC for 2024).
CREATE DATABASE IF NOT EXISTS nyc_taxi;

CREATE TABLE IF NOT EXISTS nyc_taxi.trips
(
    VendorID               Nullable(Int32),
    tpep_pickup_datetime   DateTime64(6),
    tpep_dropoff_datetime  DateTime64(6),
    passenger_count        Nullable(Int64),
    trip_distance          Nullable(Float64),
    RatecodeID             Nullable(Int64),
    store_and_fwd_flag     Nullable(String),
    PULocationID           Int32,
    DOLocationID           Int32,
    payment_type           Nullable(Int64),
    fare_amount            Nullable(Float64),
    extra                  Nullable(Float64),
    mta_tax                Nullable(Float64),
    tip_amount             Nullable(Float64),
    tolls_amount           Nullable(Float64),
    improvement_surcharge  Nullable(Float64),
    total_amount           Nullable(Float64),
    congestion_surcharge   Nullable(Float64),
    Airport_fee            Nullable(Float64)
)
ENGINE = MergeTree
ORDER BY (tpep_pickup_datetime, PULocationID);

CREATE TABLE IF NOT EXISTS nyc_taxi.zones
(
    LocationID   Int32,
    Borough      String,
    Zone         String,
    service_zone String
)
ENGINE = MergeTree
ORDER BY LocationID;
