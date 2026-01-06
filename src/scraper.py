"""Firecrawl-based scraper for HRNZ website."""

import time
from datetime import date, timedelta
from typing import List, Dict, Any, Optional

import requests
from firecrawl import FirecrawlApp

from src.config import ScraperConfig
from src.logger import get_logger

logger = get_logger(__name__)


class HRNZScraper:
    """Scraper for HRNZ harness racing data using Firecrawl."""

    # URL patterns for HRNZ website
    RESULTS_URL = "/racing/fields-results"
    CALENDAR_URL = "/racing/calendar"
    MEETING_URL_PATTERN = "/racing/meeting/{date}-{venue}"

    def __init__(self, config: ScraperConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self.firecrawl = FirecrawlApp(api_key=config.firecrawl_api_key)
        self.logger = get_logger(__name__)

    def _build_url(self, path: str) -> str:
        """Build full URL from path."""
        if path.startswith("http"):
            return path
        return f"{self.base_url}{path}"

    def _delay(self):
        """Apply delay between requests to be respectful."""
        if self.config.request_delay_seconds > 0:
            time.sleep(self.config.request_delay_seconds)

    def has_races_on_date(self, target_date: date) -> bool:
        """
        Check if there are races on a given date using FREE HTTP request.
        This avoids using Firecrawl credits on days with no races.

        Args:
            target_date: Date to check

        Returns:
            True if races exist, False otherwise
        """
        url = f"{self.base_url}{self.RESULTS_URL}?date={target_date.strftime('%Y-%m-%d')}"

        try:
            # Use free requests library instead of Firecrawl
            response = requests.get(url, timeout=10, headers={
                "User-Agent": "Mozilla/5.0 (compatible; HRNZCrawler/1.0)"
            })

            if response.status_code != 200:
                self.logger.warning(
                    "Failed to check races",
                    date=str(target_date),
                    status=response.status_code
                )
                return True  # Assume races exist if check fails

            content = response.text.lower()

            # Check for indicators of no races
            no_race_indicators = [
                "no races",
                "no meetings",
                "no results",
                "no race meetings",
                "nothing scheduled",
            ]

            for indicator in no_race_indicators:
                if indicator in content:
                    self.logger.info(
                        "No races found for date (skipping Firecrawl)",
                        date=str(target_date)
                    )
                    return False

            # Check for positive indicators of races
            race_indicators = ["race 1", "race1", "r1", "meeting", "result"]
            for indicator in race_indicators:
                if indicator in content:
                    return True

            # If page has substantial content, assume races exist
            return len(content) > 5000

        except Exception as e:
            self.logger.warning(
                "Error checking for races, will try Firecrawl",
                date=str(target_date),
                error=str(e)
            )
            return True  # Assume races exist if check fails

    def scrape_page(
        self,
        url: str,
        formats: List[str] = None,
        only_main_content: bool = True,
        wait_for: int = 2000,
    ) -> Dict[str, Any]:
        """
        Scrape a single page using Firecrawl.

        Args:
            url: URL to scrape
            formats: Output formats (default: ["markdown"])
            only_main_content: Skip headers/footers/navs
            wait_for: Wait time in ms for JS rendering

        Returns:
            Firecrawl response with scraped content
        """
        if formats is None:
            formats = ["markdown"]

        full_url = self._build_url(url)
        self.logger.info("Scraping page", url=full_url)

        try:
            result = self.firecrawl.scrape_url(
                full_url,
                params={
                    "formats": formats,
                    "onlyMainContent": only_main_content,
                    "waitFor": wait_for,
                    # Exclude non-essential elements to reduce cost
                    "excludeTags": [
                        "nav",
                        "footer",
                        "header",
                        "aside",
                        "script",
                        "style",
                        "iframe",
                        "video",
                        "audio",
                        "img",
                        "picture",
                        "figure",
                        "advertisement",
                        ".social",
                        ".share",
                        ".comments",
                        ".related",
                        ".sidebar",
                        ".ad",
                        ".advertisement",
                        ".podcast",
                        ".news",
                        ".video-player",
                    ],
                },
            )
            self._delay()
            return result

        except Exception as e:
            self.logger.error("Failed to scrape page", url=full_url, error=str(e))
            raise

    def scrape_results_page(self, target_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Scrape the main results/fields page for a specific date.

        Args:
            target_date: Date to get results for (default: today)

        Returns:
            Scraped content with results data
        """
        if target_date is None:
            target_date = date.today()

        # HRNZ results page with date filter
        url = f"{self.RESULTS_URL}?date={target_date.strftime('%Y-%m-%d')}"

        self.logger.info("Scraping results page", date=str(target_date))
        return self.scrape_page(url)

    def scrape_meeting_page(self, meeting_url: str) -> Dict[str, Any]:
        """
        Scrape a specific meeting page.

        Args:
            meeting_url: URL path to the meeting page

        Returns:
            Scraped content with meeting and race data
        """
        self.logger.info("Scraping meeting page", url=meeting_url)
        return self.scrape_page(meeting_url, formats=["markdown", "html"])

    def scrape_calendar(self, year: int = None, month: int = None) -> Dict[str, Any]:
        """
        Scrape the racing calendar page.

        Args:
            year: Year to get calendar for
            month: Month to get calendar for

        Returns:
            Scraped calendar content
        """
        if year is None:
            year = date.today().year
        if month is None:
            month = date.today().month

        url = f"{self.CALENDAR_URL}?year={year}&month={month}"
        self.logger.info("Scraping calendar", year=year, month=month)
        return self.scrape_page(url)

    def discover_meeting_urls(self, start_date: date, end_date: date) -> List[str]:
        """
        Discover meeting URLs for a date range by scraping the calendar/results pages.

        Args:
            start_date: Start of date range
            end_date: End of date range

        Returns:
            List of meeting page URLs
        """
        meeting_urls = []
        current_date = start_date

        while current_date <= end_date:
            try:
                result = self.scrape_results_page(current_date)
                content = result.get("markdown", "") or result.get("html", "")

                # Extract meeting links from content
                import re
                meeting_pattern = r"/racing/meeting/[^\s\"\')>]+"
                matches = re.findall(meeting_pattern, content)

                for match in matches:
                    if match not in meeting_urls:
                        meeting_urls.append(match)
                        self.logger.debug("Found meeting URL", url=match)

            except Exception as e:
                self.logger.warning(
                    "Failed to discover meetings for date",
                    date=str(current_date),
                    error=str(e),
                )

            current_date += timedelta(days=1)

        self.logger.info(
            "Discovered meeting URLs",
            count=len(meeting_urls),
            date_range=f"{start_date} to {end_date}",
        )

        return meeting_urls

    def get_date_range_for_scrape(self, is_initial: bool = False) -> tuple[date, date]:
        """
        Get the date range to scrape based on configuration.

        Args:
            is_initial: Whether this is the initial historical scrape

        Returns:
            Tuple of (start_date, end_date)
        """
        end_date = date.today()

        if is_initial:
            days = self.config.initial_scrape_days
        else:
            days = self.config.daily_scrape_days

        start_date = end_date - timedelta(days=days - 1)

        return start_date, end_date

