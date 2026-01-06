-- Migration 006: Create Update Triggers
-- Automatically update the updated_at timestamp

CREATE OR REPLACE FUNCTION bronze.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply trigger to all tables with updated_at column
DROP TRIGGER IF EXISTS update_meetings_updated_at ON bronze.meetings;
CREATE TRIGGER update_meetings_updated_at
    BEFORE UPDATE ON bronze.meetings
    FOR EACH ROW
    EXECUTE FUNCTION bronze.update_updated_at_column();

DROP TRIGGER IF EXISTS update_races_updated_at ON bronze.races;
CREATE TRIGGER update_races_updated_at
    BEFORE UPDATE ON bronze.races
    FOR EACH ROW
    EXECUTE FUNCTION bronze.update_updated_at_column();

DROP TRIGGER IF EXISTS update_competitors_updated_at ON bronze.competitors;
CREATE TRIGGER update_competitors_updated_at
    BEFORE UPDATE ON bronze.competitors
    FOR EACH ROW
    EXECUTE FUNCTION bronze.update_updated_at_column();

