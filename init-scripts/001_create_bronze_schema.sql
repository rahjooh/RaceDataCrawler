-- Migration 001: Create Bronze Schema
-- Bronze layer stores raw data as-is from the source

CREATE SCHEMA IF NOT EXISTS bronze;

-- Grant usage on schema
GRANT USAGE ON SCHEMA bronze TO PUBLIC;

