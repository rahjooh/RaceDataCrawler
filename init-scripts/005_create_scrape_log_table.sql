-- Migration 005: Create Scrape Log Table
-- Tracks scraping history and prevents duplicate scrapes

CREATE TABLE IF NOT EXISTS bronze.scrape_log (
    id SERIAL PRIMARY KEY,
    scrape_date DATE NOT NULL,
    url VARCHAR(1000) NOT NULL,
    page_type VARCHAR(50),                   -- "meeting", "race", "results"
    status VARCHAR(20) NOT NULL,             -- "success", "failed", "partial"
    records_inserted INTEGER DEFAULT 0,
    records_updated INTEGER DEFAULT 0,
    error_message TEXT,
    duration_seconds DECIMAL(10, 3),
    firecrawl_credits_used INTEGER,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE,
    
    -- Unique constraint to track daily scrapes per URL
    UNIQUE(scrape_date, url)
);

-- Index for querying scrape history
CREATE INDEX IF NOT EXISTS idx_scrape_log_date ON bronze.scrape_log(scrape_date);
CREATE INDEX IF NOT EXISTS idx_scrape_log_status ON bronze.scrape_log(status);

