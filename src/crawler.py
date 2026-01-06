"""Main crawler orchestrator for HRNZ data collection."""

import time
from datetime import date, timedelta
from typing import Optional

from src.config import Config
from src.database import Database
from src.scraper import HRNZScraper
from src.parser import HRNZParser
from src.logger import get_logger

logger = get_logger(__name__)


class HRNZCrawler:
    """
    Main crawler that orchestrates scraping, parsing, and storing HRNZ data.

    This crawler:
    1. Discovers meeting URLs from the results/calendar pages
    2. Scrapes each meeting page for race results
    3. Parses the HTML/markdown content to extract structured data
    4. Stores everything in PostgreSQL bronze schema
    """

    def __init__(self, config: Config):
        self.config = config
        self.db = Database(config.database)
        self.scraper = HRNZScraper(config.scraper)
        self.parser = HRNZParser()
        self.logger = get_logger(__name__)

    def run(self, is_initial: bool = False, specific_date: Optional[date] = None):
        """
        Run the crawler.

        Args:
            is_initial: If True, scrape historical data based on INITIAL_SCRAPE_DAYS
            specific_date: If provided, only scrape this specific date
        """
        self.logger.info(
            "Starting HRNZ crawler",
            is_initial=is_initial,
            specific_date=str(specific_date) if specific_date else None,
        )

        start_time = time.time()
        total_meetings = 0
        total_races = 0
        total_competitors = 0

        try:
            if specific_date:
                start_date = end_date = specific_date
            else:
                start_date, end_date = self.scraper.get_date_range_for_scrape(is_initial)

            self.logger.info(
                "Scraping date range",
                start_date=str(start_date),
                end_date=str(end_date),
            )

            # Process each date in range
            current_date = start_date
            while current_date <= end_date:
                try:
                    stats = self._process_date(current_date)
                    total_meetings += stats.get("meetings", 0)
                    total_races += stats.get("races", 0)
                    total_competitors += stats.get("competitors", 0)
                except Exception as e:
                    self.logger.error(
                        "Failed to process date",
                        date=str(current_date),
                        error=str(e),
                    )

                current_date += timedelta(days=1)

        except Exception as e:
            self.logger.error("Crawler failed", error=str(e))
            raise

        duration = time.time() - start_time
        self.logger.info(
            "Crawler completed",
            duration_seconds=round(duration, 2),
            total_meetings=total_meetings,
            total_races=total_races,
            total_competitors=total_competitors,
        )

    def _process_date(self, target_date: date) -> dict:
        """
        Process all meetings for a specific date.

        Args:
            target_date: Date to process

        Returns:
            Statistics dictionary with counts
        """
        stats = {"meetings": 0, "races": 0, "competitors": 0}

        self.logger.info("Processing date", date=str(target_date))

        # COST OPTIMIZATION: Check if races exist using FREE HTTP request
        # This avoids wasting Firecrawl credits on days with no races
        if not self.scraper.has_races_on_date(target_date):
            self.logger.info(
                "Skipping date - no races scheduled (0 Firecrawl credits used)",
                date=str(target_date)
            )
            return stats

        # Races exist, use Firecrawl to get detailed data
        try:
            result = self.scraper.scrape_results_page(target_date)
        except Exception as e:
            self.logger.error(
                "Failed to scrape results page",
                date=str(target_date),
                error=str(e),
            )
            return stats

        # Log the scrape
        url = f"{self.scraper.RESULTS_URL}?date={target_date.strftime('%Y-%m-%d')}"
        log_id = self.db.log_scrape_start(target_date, url, "results")

        try:
            # Parse the content
            content = result.get("markdown", "") or result.get("html", "")

            if not content:
                self.logger.warning("No content received", date=str(target_date))
                self.db.log_scrape_complete(log_id, "failed", error_message="No content")
                return stats

            # Parse using markdown parser if we got markdown
            if result.get("markdown"):
                parsed = self.parser.parse_markdown_content(result["markdown"])
            else:
                parsed = self.parser.parse_results_page(
                    result.get("html", ""),
                    page_url=url,
                )

            # Store the data
            if parsed.get("meeting"):
                stats = self._store_meeting_data(parsed, target_date)

            self.db.log_scrape_complete(
                log_id,
                "success",
                records_inserted=stats["meetings"] + stats["races"] + stats["competitors"],
            )

        except Exception as e:
            self.logger.error(
                "Failed to process results",
                date=str(target_date),
                error=str(e),
            )
            self.db.log_scrape_complete(log_id, "failed", error_message=str(e))

        return stats

    def _store_meeting_data(self, parsed_data: dict, meeting_date: date) -> dict:
        """
        Store parsed meeting data in the database.

        Args:
            parsed_data: Parsed meeting data from parser
            meeting_date: Date of the meeting

        Returns:
            Statistics dictionary
        """
        stats = {"meetings": 0, "races": 0, "competitors": 0}

        meeting_info = parsed_data.get("meeting", {})

        # Generate source ID if not present
        source_id = meeting_info.get("source_id")
        if not source_id:
            venue = meeting_info.get("venue", "unknown").lower().replace(" ", "-")
            source_id = f"{meeting_date.strftime('%Y-%m-%d')}-{venue}"

        # Upsert meeting
        meeting_id = self.db.upsert_meeting(
            source_id=source_id,
            meeting_name=meeting_info.get("meeting_name") or f"Meeting {meeting_date}",
            meeting_date=meeting_info.get("meeting_date") or meeting_date,
            venue=meeting_info.get("venue"),
            meeting_type=meeting_info.get("meeting_type", "Harness"),
            track_condition=meeting_info.get("track_condition"),
            weather=meeting_info.get("weather"),
            raw_data={"source": "hrnz", "parsed": meeting_info},
        )
        stats["meetings"] = 1

        self.logger.debug(
            "Stored meeting",
            meeting_id=meeting_id,
            source_id=source_id,
        )

        # Process races
        for race_data in parsed_data.get("races", []):
            try:
                race_stats = self._store_race_data(meeting_id, source_id, race_data)
                stats["races"] += race_stats.get("races", 0)
                stats["competitors"] += race_stats.get("competitors", 0)
            except Exception as e:
                self.logger.error(
                    "Failed to store race",
                    race_number=race_data.get("race_number"),
                    error=str(e),
                )

        return stats

    def _store_race_data(
        self, meeting_id: int, meeting_source_id: str, race_data: dict
    ) -> dict:
        """
        Store a single race and its competitors.

        Args:
            meeting_id: Database ID of the meeting
            meeting_source_id: Source ID of the meeting
            race_data: Parsed race data

        Returns:
            Statistics dictionary
        """
        stats = {"races": 0, "competitors": 0}

        race_number = race_data.get("race_number")
        if not race_number:
            return stats

        # Generate race source ID
        race_source_id = f"{meeting_source_id}-R{race_number}"

        # Upsert race
        race_id = self.db.upsert_race(
            meeting_id=meeting_id,
            source_id=race_source_id,
            race_number=race_number,
            race_name=race_data.get("race_name"),
            race_class=race_data.get("race_class"),
            distance_meters=race_data.get("distance_meters"),
            distance_raw=race_data.get("distance_raw"),
            start_time=race_data.get("start_time"),
            start_time_raw=race_data.get("start_time_raw"),
            stake_money=race_data.get("stake_money"),
            stake_money_raw=race_data.get("stake_money_raw"),
            race_type=race_data.get("race_type"),
            track_rating=race_data.get("track_rating"),
            conditions=race_data.get("conditions"),
            raw_data={"source": "hrnz", "parsed": race_data},
        )
        stats["races"] = 1

        self.logger.debug(
            "Stored race",
            race_id=race_id,
            race_number=race_number,
        )

        # Process competitors
        for i, comp_data in enumerate(race_data.get("competitors", []), start=1):
            try:
                # Ensure horse_number is set
                horse_number = comp_data.get("horse_number") or i

                self.db.upsert_competitor(
                    race_id=race_id,
                    horse_name=comp_data.get("horse_name", f"Unknown-{i}"),
                    horse_number=horse_number,
                    source_id=f"{race_source_id}-{horse_number}",
                    horse_age=comp_data.get("horse_age"),
                    horse_sex=comp_data.get("horse_sex"),
                    horse_color=comp_data.get("horse_color"),
                    horse_sire=comp_data.get("horse_sire"),
                    horse_dam=comp_data.get("horse_dam"),
                    trainer_name=comp_data.get("trainer_name"),
                    trainer_location=comp_data.get("trainer_location"),
                    driver_name=comp_data.get("driver_name"),
                    owner_name=comp_data.get("owner_name"),
                    barrier=comp_data.get("barrier"),
                    handicap_meters=comp_data.get("handicap_meters"),
                    handicap_raw=comp_data.get("handicap_raw"),
                    weight_carried=comp_data.get("weight_carried"),
                    finish_position=comp_data.get("finish_position"),
                    finish_position_raw=comp_data.get("finish_position_raw"),
                    finishing_time=comp_data.get("finishing_time"),
                    finishing_time_seconds=comp_data.get("finishing_time_seconds"),
                    margin=comp_data.get("margin"),
                    sectional_times=comp_data.get("sectional_times"),
                    starting_price=comp_data.get("starting_price"),
                    starting_price_raw=comp_data.get("starting_price_raw"),
                    tote_win=comp_data.get("tote_win"),
                    tote_place=comp_data.get("tote_place"),
                    is_scratched=comp_data.get("is_scratched", False),
                    scratch_reason=comp_data.get("scratch_reason"),
                    raw_data={"source": "hrnz", "parsed": comp_data},
                )
                stats["competitors"] += 1

            except Exception as e:
                self.logger.error(
                    "Failed to store competitor",
                    horse_name=comp_data.get("horse_name"),
                    error=str(e),
                )

        return stats

