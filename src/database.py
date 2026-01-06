"""Database operations for HRNZ scraper."""

import json
from datetime import datetime, date
from typing import Optional
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor, Json

from src.config import DatabaseConfig
from src.logger import get_logger

logger = get_logger(__name__)


class Database:
    """PostgreSQL database handler for bronze schema."""

    def __init__(self, config: DatabaseConfig):
        self.config = config
        self._connection = None

    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = psycopg2.connect(
            host=self.config.host,
            port=self.config.port,
            user=self.config.user,
            password=self.config.password,
            dbname=self.config.database,
        )
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()

    @contextmanager
    def get_cursor(self, dict_cursor: bool = True):
        """Context manager for database cursors."""
        with self.get_connection() as conn:
            cursor_factory = RealDictCursor if dict_cursor else None
            cursor = conn.cursor(cursor_factory=cursor_factory)
            try:
                yield cursor
            finally:
                cursor.close()

    # =========================================================================
    # Meeting Operations
    # =========================================================================

    def upsert_meeting(
        self,
        source_id: str,
        meeting_name: str,
        meeting_date: date,
        venue: Optional[str] = None,
        meeting_type: Optional[str] = None,
        track_condition: Optional[str] = None,
        weather: Optional[str] = None,
        raw_data: Optional[dict] = None,
    ) -> int:
        """Insert or update a meeting, return the meeting ID."""
        query = """
            INSERT INTO bronze.meetings (
                source_id, meeting_name, meeting_date, venue, meeting_type,
                track_condition, weather, raw_data, scraped_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (source_id) DO UPDATE SET
                meeting_name = EXCLUDED.meeting_name,
                meeting_date = EXCLUDED.meeting_date,
                venue = EXCLUDED.venue,
                meeting_type = EXCLUDED.meeting_type,
                track_condition = EXCLUDED.track_condition,
                weather = EXCLUDED.weather,
                raw_data = EXCLUDED.raw_data,
                scraped_at = EXCLUDED.scraped_at
            RETURNING id
        """
        with self.get_cursor() as cursor:
            cursor.execute(
                query,
                (
                    source_id,
                    meeting_name,
                    meeting_date,
                    venue,
                    meeting_type,
                    track_condition,
                    weather,
                    Json(raw_data) if raw_data else None,
                    datetime.now(),
                ),
            )
            result = cursor.fetchone()
            meeting_id = result["id"]
            logger.debug("Upserted meeting", source_id=source_id, meeting_id=meeting_id)
            return meeting_id

    def get_meeting_by_source_id(self, source_id: str) -> Optional[dict]:
        """Get meeting by source ID."""
        query = "SELECT * FROM bronze.meetings WHERE source_id = %s"
        with self.get_cursor() as cursor:
            cursor.execute(query, (source_id,))
            return cursor.fetchone()

    # =========================================================================
    # Race Operations
    # =========================================================================

    def upsert_race(
        self,
        meeting_id: int,
        source_id: str,
        race_number: int,
        race_name: Optional[str] = None,
        race_class: Optional[str] = None,
        distance_meters: Optional[int] = None,
        distance_raw: Optional[str] = None,
        start_time: Optional[str] = None,
        start_time_raw: Optional[str] = None,
        stake_money: Optional[float] = None,
        stake_money_raw: Optional[str] = None,
        race_type: Optional[str] = None,
        track_rating: Optional[str] = None,
        conditions: Optional[str] = None,
        raw_data: Optional[dict] = None,
    ) -> int:
        """Insert or update a race, return the race ID."""
        query = """
            INSERT INTO bronze.races (
                meeting_id, source_id, race_number, race_name, race_class,
                distance_meters, distance_raw, start_time, start_time_raw,
                stake_money, stake_money_raw, race_type, track_rating,
                conditions, raw_data, scraped_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (source_id) DO UPDATE SET
                meeting_id = EXCLUDED.meeting_id,
                race_number = EXCLUDED.race_number,
                race_name = EXCLUDED.race_name,
                race_class = EXCLUDED.race_class,
                distance_meters = EXCLUDED.distance_meters,
                distance_raw = EXCLUDED.distance_raw,
                start_time = EXCLUDED.start_time,
                start_time_raw = EXCLUDED.start_time_raw,
                stake_money = EXCLUDED.stake_money,
                stake_money_raw = EXCLUDED.stake_money_raw,
                race_type = EXCLUDED.race_type,
                track_rating = EXCLUDED.track_rating,
                conditions = EXCLUDED.conditions,
                raw_data = EXCLUDED.raw_data,
                scraped_at = EXCLUDED.scraped_at
            RETURNING id
        """
        with self.get_cursor() as cursor:
            cursor.execute(
                query,
                (
                    meeting_id,
                    source_id,
                    race_number,
                    race_name,
                    race_class,
                    distance_meters,
                    distance_raw,
                    start_time,
                    start_time_raw,
                    stake_money,
                    stake_money_raw,
                    race_type,
                    track_rating,
                    conditions,
                    Json(raw_data) if raw_data else None,
                    datetime.now(),
                ),
            )
            result = cursor.fetchone()
            race_id = result["id"]
            logger.debug("Upserted race", source_id=source_id, race_id=race_id)
            return race_id

    def get_race_by_source_id(self, source_id: str) -> Optional[dict]:
        """Get race by source ID."""
        query = "SELECT * FROM bronze.races WHERE source_id = %s"
        with self.get_cursor() as cursor:
            cursor.execute(query, (source_id,))
            return cursor.fetchone()

    # =========================================================================
    # Competitor Operations
    # =========================================================================

    def upsert_competitor(
        self,
        race_id: int,
        horse_name: str,
        horse_number: Optional[int] = None,
        source_id: Optional[str] = None,
        horse_age: Optional[int] = None,
        horse_sex: Optional[str] = None,
        horse_color: Optional[str] = None,
        horse_sire: Optional[str] = None,
        horse_dam: Optional[str] = None,
        trainer_name: Optional[str] = None,
        trainer_location: Optional[str] = None,
        driver_name: Optional[str] = None,
        owner_name: Optional[str] = None,
        barrier: Optional[int] = None,
        handicap_meters: Optional[int] = None,
        handicap_raw: Optional[str] = None,
        weight_carried: Optional[float] = None,
        finish_position: Optional[int] = None,
        finish_position_raw: Optional[str] = None,
        finishing_time: Optional[str] = None,
        finishing_time_seconds: Optional[float] = None,
        margin: Optional[str] = None,
        sectional_times: Optional[str] = None,
        starting_price: Optional[float] = None,
        starting_price_raw: Optional[str] = None,
        tote_win: Optional[float] = None,
        tote_place: Optional[float] = None,
        is_scratched: bool = False,
        scratch_reason: Optional[str] = None,
        raw_data: Optional[dict] = None,
    ) -> int:
        """Insert or update a competitor, return the competitor ID."""
        query = """
            INSERT INTO bronze.competitors (
                race_id, source_id, horse_name, horse_number, horse_age,
                horse_sex, horse_color, horse_sire, horse_dam,
                trainer_name, trainer_location, driver_name, owner_name,
                barrier, handicap_meters, handicap_raw, weight_carried,
                finish_position, finish_position_raw, finishing_time,
                finishing_time_seconds, margin, sectional_times,
                starting_price, starting_price_raw, tote_win, tote_place,
                is_scratched, scratch_reason, raw_data, scraped_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s
            )
            ON CONFLICT (race_id, horse_number) DO UPDATE SET
                source_id = EXCLUDED.source_id,
                horse_name = EXCLUDED.horse_name,
                horse_age = EXCLUDED.horse_age,
                horse_sex = EXCLUDED.horse_sex,
                horse_color = EXCLUDED.horse_color,
                horse_sire = EXCLUDED.horse_sire,
                horse_dam = EXCLUDED.horse_dam,
                trainer_name = EXCLUDED.trainer_name,
                trainer_location = EXCLUDED.trainer_location,
                driver_name = EXCLUDED.driver_name,
                owner_name = EXCLUDED.owner_name,
                barrier = EXCLUDED.barrier,
                handicap_meters = EXCLUDED.handicap_meters,
                handicap_raw = EXCLUDED.handicap_raw,
                weight_carried = EXCLUDED.weight_carried,
                finish_position = EXCLUDED.finish_position,
                finish_position_raw = EXCLUDED.finish_position_raw,
                finishing_time = EXCLUDED.finishing_time,
                finishing_time_seconds = EXCLUDED.finishing_time_seconds,
                margin = EXCLUDED.margin,
                sectional_times = EXCLUDED.sectional_times,
                starting_price = EXCLUDED.starting_price,
                starting_price_raw = EXCLUDED.starting_price_raw,
                tote_win = EXCLUDED.tote_win,
                tote_place = EXCLUDED.tote_place,
                is_scratched = EXCLUDED.is_scratched,
                scratch_reason = EXCLUDED.scratch_reason,
                raw_data = EXCLUDED.raw_data,
                scraped_at = EXCLUDED.scraped_at
            RETURNING id
        """
        with self.get_cursor() as cursor:
            cursor.execute(
                query,
                (
                    race_id,
                    source_id,
                    horse_name,
                    horse_number,
                    horse_age,
                    horse_sex,
                    horse_color,
                    horse_sire,
                    horse_dam,
                    trainer_name,
                    trainer_location,
                    driver_name,
                    owner_name,
                    barrier,
                    handicap_meters,
                    handicap_raw,
                    weight_carried,
                    finish_position,
                    finish_position_raw,
                    finishing_time,
                    finishing_time_seconds,
                    margin,
                    sectional_times,
                    starting_price,
                    starting_price_raw,
                    tote_win,
                    tote_place,
                    is_scratched,
                    scratch_reason,
                    Json(raw_data) if raw_data else None,
                    datetime.now(),
                ),
            )
            result = cursor.fetchone()
            competitor_id = result["id"]
            logger.debug(
                "Upserted competitor",
                horse_name=horse_name,
                competitor_id=competitor_id,
            )
            return competitor_id

    # =========================================================================
    # Scrape Log Operations
    # =========================================================================

    def log_scrape_start(self, scrape_date: date, url: str, page_type: str) -> int:
        """Log the start of a scrape operation."""
        query = """
            INSERT INTO bronze.scrape_log (scrape_date, url, page_type, status, started_at)
            VALUES (%s, %s, %s, 'started', %s)
            ON CONFLICT (scrape_date, url) DO UPDATE SET
                status = 'started',
                started_at = EXCLUDED.started_at,
                error_message = NULL
            RETURNING id
        """
        with self.get_cursor() as cursor:
            cursor.execute(query, (scrape_date, url, page_type, datetime.now()))
            return cursor.fetchone()["id"]

    def log_scrape_complete(
        self,
        log_id: int,
        status: str,
        records_inserted: int = 0,
        records_updated: int = 0,
        error_message: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        firecrawl_credits_used: Optional[int] = None,
    ):
        """Log the completion of a scrape operation."""
        query = """
            UPDATE bronze.scrape_log SET
                status = %s,
                records_inserted = %s,
                records_updated = %s,
                error_message = %s,
                duration_seconds = %s,
                firecrawl_credits_used = %s,
                completed_at = %s
            WHERE id = %s
        """
        with self.get_cursor() as cursor:
            cursor.execute(
                query,
                (
                    status,
                    records_inserted,
                    records_updated,
                    error_message,
                    duration_seconds,
                    firecrawl_credits_used,
                    datetime.now(),
                    log_id,
                ),
            )

    def was_url_scraped_today(self, url: str) -> bool:
        """Check if URL was already successfully scraped today."""
        query = """
            SELECT 1 FROM bronze.scrape_log
            WHERE url = %s AND scrape_date = %s AND status = 'success'
            LIMIT 1
        """
        with self.get_cursor() as cursor:
            cursor.execute(query, (url, date.today()))
            return cursor.fetchone() is not None

    def get_latest_meeting_date(self) -> Optional[date]:
        """Get the most recent meeting date in the database."""
        query = "SELECT MAX(meeting_date) as max_date FROM bronze.meetings"
        with self.get_cursor() as cursor:
            cursor.execute(query)
            result = cursor.fetchone()
            return result["max_date"] if result else None

