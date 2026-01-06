-- Migration 003: Create Races Table
-- Stores individual race information within a meeting

CREATE TABLE IF NOT EXISTS bronze.races (
    id SERIAL PRIMARY KEY,
    meeting_id INTEGER REFERENCES bronze.meetings(id) ON DELETE CASCADE,
    source_id VARCHAR(100) UNIQUE,           -- Original race ID from HRNZ
    race_number INTEGER NOT NULL,
    race_name VARCHAR(255),
    race_class VARCHAR(100),
    distance_meters INTEGER,
    distance_raw VARCHAR(50),                -- Keep original format
    start_time TIME,
    start_time_raw VARCHAR(50),              -- Keep original format
    stake_money DECIMAL(12, 2),
    stake_money_raw VARCHAR(50),             -- Keep original format
    race_type VARCHAR(100),                  -- e.g., "Mobile Pace", "Stand Trot"
    track_rating VARCHAR(50),
    conditions VARCHAR(500),                 -- Race conditions/eligibility
    raw_data JSONB,                          -- Store complete raw JSON
    scraped_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_races_meeting_id ON bronze.races(meeting_id);
CREATE INDEX IF NOT EXISTS idx_races_source_id ON bronze.races(source_id);
CREATE INDEX IF NOT EXISTS idx_races_race_number ON bronze.races(race_number);

