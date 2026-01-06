-- Migration 004: Create Competitors/Starters Table
-- Stores competitor/horse information for each race with results

CREATE TABLE IF NOT EXISTS bronze.competitors (
    id SERIAL PRIMARY KEY,
    race_id INTEGER REFERENCES bronze.races(id) ON DELETE CASCADE,
    source_id VARCHAR(100),                  -- Original ID from HRNZ
    
    -- Horse information
    horse_name VARCHAR(255) NOT NULL,
    horse_number INTEGER,                    -- Barrier/number drawn
    horse_age INTEGER,
    horse_sex VARCHAR(20),                   -- e.g., "Gelding", "Mare", "Stallion"
    horse_color VARCHAR(50),
    horse_sire VARCHAR(255),                 -- Father
    horse_dam VARCHAR(255),                  -- Mother
    
    -- Connections
    trainer_name VARCHAR(255),
    trainer_location VARCHAR(255),
    driver_name VARCHAR(255),
    owner_name VARCHAR(500),
    
    -- Race specific
    barrier INTEGER,
    handicap_meters INTEGER,
    handicap_raw VARCHAR(50),                -- Keep original format
    weight_carried DECIMAL(5, 2),
    
    -- Results (NULL if race not yet run)
    finish_position INTEGER,
    finish_position_raw VARCHAR(20),         -- e.g., "1", "2", "SCR", "DNF"
    finishing_time VARCHAR(50),              -- Race time as string
    finishing_time_seconds DECIMAL(10, 3),   -- Converted to seconds
    margin VARCHAR(100),                     -- Margin behind winner
    sectional_times VARCHAR(255),            -- Quarter times etc.
    
    -- Betting
    starting_price DECIMAL(8, 2),
    starting_price_raw VARCHAR(50),          -- Keep original format
    tote_win DECIMAL(8, 2),
    tote_place DECIMAL(8, 2),
    
    -- Status
    is_scratched BOOLEAN DEFAULT FALSE,
    scratch_reason VARCHAR(255),
    
    -- Raw data
    raw_data JSONB,                          -- Store complete raw JSON
    scraped_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Ensure unique competitor per race
    UNIQUE(race_id, horse_number)
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_competitors_race_id ON bronze.competitors(race_id);
CREATE INDEX IF NOT EXISTS idx_competitors_horse_name ON bronze.competitors(horse_name);
CREATE INDEX IF NOT EXISTS idx_competitors_trainer ON bronze.competitors(trainer_name);
CREATE INDEX IF NOT EXISTS idx_competitors_driver ON bronze.competitors(driver_name);
CREATE INDEX IF NOT EXISTS idx_competitors_finish ON bronze.competitors(finish_position);

