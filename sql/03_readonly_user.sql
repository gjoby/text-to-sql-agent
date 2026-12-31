-- A read-only user for the agent. readonly = 2 means it can read and change query
-- settings (row and time caps) but can't write, create or drop anything.
-- Replace the password before running; never commit the real one.
CREATE USER IF NOT EXISTS taxi_agent IDENTIFIED BY 'CHANGE-ME-long-random-password'
    SETTINGS readonly = 2, max_execution_time = 30, max_result_rows = 10000;
GRANT SELECT ON nyc_taxi.* TO taxi_agent;
GRANT SELECT ON system.tables TO taxi_agent;
GRANT SELECT ON system.columns TO taxi_agent;
