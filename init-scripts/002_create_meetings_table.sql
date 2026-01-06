-- Migration 002: Create Meetings Table
-- Stores race meeting/venue information

CREATE TABLE IF NOT EXISTS bronze.meetings (
    id SERIAL PRIMARY KEY,
    source_id VARCHAR(100) UNIQUE,           -- Original ID from HRNZ
    meeting_name VARCHAR(255) NOT NULL,
    venue VARCHAR(255),
    meeting_date DATE NOT NULL,
    meeting_type VARCHAR(100),               -- e.g., "Harness", "Trot"
    track_condition VARCHAR(100),
    weather VARCHAR(100),
    raw_data JSONB,                          -- Store complete raw JSON for future reference
    scraped_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_meetings_date ON bronze.meetings(meeting_date);
CREATE INDEX IF NOT EXISTS idx_meetings_venue ON bronze.meetings(venue);
CREATE INDEX IF NOT EXISTS idx_meetings_source_id ON bronze.meetings(source_id);

