"""Parser for extracting race data from HRNZ website content."""

import re
from datetime import datetime, date
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup

from src.logger import get_logger

logger = get_logger(__name__)


def parse_date(date_str: str) -> Optional[date]:
    """Parse various date formats to date object."""
    if not date_str:
        return None

    date_str = date_str.strip()

    # Common date formats
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d %B %Y",
        "%d %b %Y",
        "%A, %d %B %Y",
        "%A %d %B %Y",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue

    logger.warning("Could not parse date", date_str=date_str)
    return None


def parse_time(time_str: str) -> Optional[str]:
    """Parse time string to standardized format."""
    if not time_str:
        return None

    time_str = time_str.strip()

    # Match common time patterns
    patterns = [
        r"(\d{1,2}):(\d{2})\s*(am|pm)?",
        r"(\d{1,2})\.(\d{2})\s*(am|pm)?",
    ]

    for pattern in patterns:
        match = re.search(pattern, time_str.lower())
        if match:
            hour, minute = int(match.group(1)), int(match.group(2))
            period = match.group(3) if len(match.groups()) > 2 else None

            if period == "pm" and hour < 12:
                hour += 12
            elif period == "am" and hour == 12:
                hour = 0

            return f"{hour:02d}:{minute:02d}:00"

    return None


def parse_distance(distance_str: str) -> tuple[Optional[int], str]:
    """Parse distance string to meters and keep raw value."""
    if not distance_str:
        return None, ""

    raw = distance_str.strip()

    # Extract numeric value
    match = re.search(r"(\d+(?:,\d+)?)\s*(?:m|metres|meters)?", raw.lower())
    if match:
        meters = int(match.group(1).replace(",", ""))
        return meters, raw

    return None, raw


def parse_money(money_str: str) -> tuple[Optional[float], str]:
    """Parse money string to float and keep raw value."""
    if not money_str:
        return None, ""

    raw = money_str.strip()

    # Remove currency symbols and parse
    cleaned = re.sub(r"[^\d.,]", "", raw)
    cleaned = cleaned.replace(",", "")

    try:
        return float(cleaned), raw
    except ValueError:
        return None, raw


def parse_position(position_str: str) -> tuple[Optional[int], str]:
    """Parse finish position, handling DNF, SCR etc."""
    if not position_str:
        return None, ""

    raw = position_str.strip()

    # Check for non-finishing positions
    non_finish = ["scr", "scratched", "dnf", "dns", "ur", "fell", "pu", "bd"]
    if raw.lower() in non_finish:
        return None, raw

    # Extract numeric position
    match = re.search(r"^(\d+)", raw)
    if match:
        return int(match.group(1)), raw

    return None, raw


def parse_race_time(time_str: str) -> tuple[Optional[str], Optional[float]]:
    """Parse race finishing time to string and seconds."""
    if not time_str:
        return None, None

    raw = time_str.strip()

    # Pattern: M:SS.s or MM:SS.ss
    match = re.match(r"(\d+):(\d{2})\.(\d+)", raw)
    if match:
        minutes = int(match.group(1))
        seconds = int(match.group(2))
        fraction = float(f"0.{match.group(3)}")
        total_seconds = minutes * 60 + seconds + fraction
        return raw, round(total_seconds, 3)

    # Pattern: SS.s (just seconds)
    match = re.match(r"^(\d+)\.(\d+)$", raw)
    if match:
        seconds = int(match.group(1))
        fraction = float(f"0.{match.group(2)}")
        total_seconds = seconds + fraction
        return raw, round(total_seconds, 3)

    return raw, None


def parse_price(price_str: str) -> tuple[Optional[float], str]:
    """Parse betting price/odds."""
    if not price_str:
        return None, ""

    raw = price_str.strip()

    # Handle $X.XX format
    match = re.search(r"\$?(\d+(?:\.\d+)?)", raw)
    if match:
        return float(match.group(1)), raw

    return None, raw


class HRNZParser:
    """Parser for HRNZ website HTML/Markdown content."""

    def __init__(self):
        self.logger = get_logger(__name__)

    def parse_calendar_page(self, content: str) -> List[Dict[str, Any]]:
        """
        Parse the racing calendar page to extract meeting dates and URLs.
        Returns list of meeting dictionaries.
        """
        meetings = []

        # Parse as HTML using BeautifulSoup
        soup = BeautifulSoup(content, "lxml")

        # Look for meeting links in calendar
        # HRNZ typically has links like /racing/meeting/2024-01-15-cambridge
        meeting_links = soup.find_all("a", href=re.compile(r"/racing/meeting/"))

        for link in meeting_links:
            href = link.get("href", "")
            text = link.get_text(strip=True)

            # Extract date from URL
            date_match = re.search(r"/meeting/(\d{4}-\d{2}-\d{2})", href)
            if date_match:
                meeting_date = parse_date(date_match.group(1))
                meetings.append({
                    "url": href,
                    "date": meeting_date,
                    "name": text,
                    "source_id": href.split("/")[-1] if href else None,
                })

        self.logger.info("Parsed calendar page", meetings_found=len(meetings))
        return meetings

    def parse_results_page(self, content: str, page_url: str = "") -> Dict[str, Any]:
        """
        Parse a results page to extract meeting, races, and competitors.
        Returns structured data dictionary.
        """
        result = {
            "meeting": None,
            "races": [],
            "raw_content": content[:5000] if content else None,  # Store first 5KB
        }

        soup = BeautifulSoup(content, "lxml")

        # Extract meeting info from page header
        result["meeting"] = self._extract_meeting_info(soup, page_url)

        # Extract races
        result["races"] = self._extract_races(soup)

        self.logger.info(
            "Parsed results page",
            meeting=result["meeting"].get("name") if result["meeting"] else None,
            races_found=len(result["races"]),
        )

        return result

    def _extract_meeting_info(self, soup: BeautifulSoup, page_url: str) -> Dict[str, Any]:
        """Extract meeting information from page."""
        meeting = {
            "source_id": None,
            "meeting_name": None,
            "meeting_date": None,
            "venue": None,
            "meeting_type": "Harness",
            "track_condition": None,
            "weather": None,
        }

        # Try to extract from URL
        url_match = re.search(r"/(\d{4}-\d{2}-\d{2})-([^/]+)", page_url)
        if url_match:
            meeting["meeting_date"] = parse_date(url_match.group(1))
            meeting["venue"] = url_match.group(2).replace("-", " ").title()
            meeting["source_id"] = f"{url_match.group(1)}-{url_match.group(2)}"

        # Try to find meeting title in page
        title_elem = soup.find("h1") or soup.find("h2", class_=re.compile(r"meeting|title"))
        if title_elem:
            meeting["meeting_name"] = title_elem.get_text(strip=True)

        # Look for track condition
        condition_elem = soup.find(text=re.compile(r"Track|Condition|Rating", re.I))
        if condition_elem:
            parent = condition_elem.parent
            if parent:
                meeting["track_condition"] = parent.get_text(strip=True)

        # Look for weather
        weather_elem = soup.find(text=re.compile(r"Weather", re.I))
        if weather_elem:
            parent = weather_elem.parent
            if parent:
                meeting["weather"] = parent.get_text(strip=True)

        return meeting

    def _extract_races(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract all races from the page."""
        races = []

        # Look for race sections - common patterns
        race_sections = soup.find_all(
            ["div", "section", "article"],
            class_=re.compile(r"race|result", re.I)
        )

        # Also try finding race headers
        race_headers = soup.find_all(
            ["h2", "h3", "h4"],
            text=re.compile(r"Race\s*\d+", re.I)
        )

        for header in race_headers:
            race_data = self._extract_single_race(header)
            if race_data:
                races.append(race_data)

        # If no races found via headers, try tables
        if not races:
            result_tables = soup.find_all("table", class_=re.compile(r"result|race", re.I))
            for table in result_tables:
                race_data = self._extract_race_from_table(table)
                if race_data:
                    races.append(race_data)

        return races

    def _extract_single_race(self, header_elem) -> Optional[Dict[str, Any]]:
        """Extract race data starting from a race header element."""
        race = {
            "source_id": None,
            "race_number": None,
            "race_name": None,
            "race_class": None,
            "distance_meters": None,
            "distance_raw": None,
            "start_time": None,
            "start_time_raw": None,
            "stake_money": None,
            "stake_money_raw": None,
            "race_type": None,
            "track_rating": None,
            "conditions": None,
            "competitors": [],
        }

        header_text = header_elem.get_text(strip=True)

        # Extract race number
        num_match = re.search(r"Race\s*(\d+)", header_text, re.I)
        if num_match:
            race["race_number"] = int(num_match.group(1))
            race["source_id"] = f"race-{race['race_number']}"

        # Find the parent container for this race
        parent = header_elem.find_parent(["div", "section", "article"])

        if parent:
            # Look for race name
            name_elem = parent.find(class_=re.compile(r"name|title", re.I))
            if name_elem and name_elem != header_elem:
                race["race_name"] = name_elem.get_text(strip=True)

            # Look for distance
            dist_elem = parent.find(text=re.compile(r"\d+\s*m", re.I))
            if dist_elem:
                race["distance_meters"], race["distance_raw"] = parse_distance(
                    dist_elem.strip()
                )

            # Look for stake/prize money
            stake_elem = parent.find(text=re.compile(r"\$[\d,]+", re.I))
            if stake_elem:
                race["stake_money"], race["stake_money_raw"] = parse_money(
                    stake_elem.strip()
                )

            # Find results table within this race section
            table = parent.find("table")
            if table:
                race["competitors"] = self._extract_competitors_from_table(table)

        return race if race["race_number"] else None

    def _extract_race_from_table(self, table) -> Optional[Dict[str, Any]]:
        """Extract race data from a results table."""
        race = {
            "source_id": None,
            "race_number": None,
            "race_name": None,
            "competitors": [],
        }

        # Try to find race number from table caption or preceding header
        caption = table.find("caption")
        if caption:
            text = caption.get_text(strip=True)
            num_match = re.search(r"Race\s*(\d+)", text, re.I)
            if num_match:
                race["race_number"] = int(num_match.group(1))
                race["source_id"] = f"race-{race['race_number']}"
                race["race_name"] = text

        race["competitors"] = self._extract_competitors_from_table(table)

        return race if race["competitors"] else None

    def _extract_competitors_from_table(self, table) -> List[Dict[str, Any]]:
        """Extract competitor data from a results table."""
        competitors = []

        # Find table headers to understand column structure
        headers = []
        header_row = table.find("tr")
        if header_row:
            headers = [
                th.get_text(strip=True).lower()
                for th in header_row.find_all(["th", "td"])
            ]

        # Process data rows
        rows = table.find_all("tr")[1:]  # Skip header row

        for row in rows:
            cells = row.find_all(["td", "th"])
            if not cells:
                continue

            competitor = self._parse_competitor_row(cells, headers)
            if competitor and competitor.get("horse_name"):
                competitors.append(competitor)

        return competitors

    def _parse_competitor_row(
        self, cells: list, headers: List[str]
    ) -> Dict[str, Any]:
        """Parse a single competitor row from a table."""
        comp = {
            "horse_name": None,
            "horse_number": None,
            "driver_name": None,
            "trainer_name": None,
            "finish_position": None,
            "finish_position_raw": None,
            "finishing_time": None,
            "finishing_time_seconds": None,
            "margin": None,
            "starting_price": None,
            "starting_price_raw": None,
            "barrier": None,
            "is_scratched": False,
        }

        cell_texts = [cell.get_text(strip=True) for cell in cells]

        # Map columns based on headers if available
        header_mappings = {
            "pos": "position",
            "position": "position",
            "place": "position",
            "no": "number",
            "number": "number",
            "#": "number",
            "horse": "horse",
            "name": "horse",
            "driver": "driver",
            "trainer": "trainer",
            "time": "time",
            "margin": "margin",
            "odds": "odds",
            "sp": "odds",
            "price": "odds",
            "bar": "barrier",
            "barrier": "barrier",
        }

        for i, (header, value) in enumerate(zip(headers, cell_texts)):
            mapped = header_mappings.get(header, "")

            if mapped == "position":
                comp["finish_position"], comp["finish_position_raw"] = parse_position(value)
                if value.lower() in ["scr", "scratched"]:
                    comp["is_scratched"] = True

            elif mapped == "number":
                try:
                    comp["horse_number"] = int(value)
                except ValueError:
                    pass

            elif mapped == "horse":
                comp["horse_name"] = value

            elif mapped == "driver":
                comp["driver_name"] = value

            elif mapped == "trainer":
                comp["trainer_name"] = value

            elif mapped == "time":
                comp["finishing_time"], comp["finishing_time_seconds"] = parse_race_time(value)

            elif mapped == "margin":
                comp["margin"] = value

            elif mapped == "odds":
                comp["starting_price"], comp["starting_price_raw"] = parse_price(value)

            elif mapped == "barrier":
                try:
                    comp["barrier"] = int(value)
                except ValueError:
                    pass

        # Fallback: try to infer from position if no headers
        if not headers and len(cell_texts) >= 3:
            # Common format: Pos, No, Horse, Driver, Trainer, Time, Margin, Odds
            if cell_texts[0]:
                comp["finish_position"], comp["finish_position_raw"] = parse_position(
                    cell_texts[0]
                )
            if len(cell_texts) > 1 and cell_texts[1].isdigit():
                comp["horse_number"] = int(cell_texts[1])
            if len(cell_texts) > 2:
                comp["horse_name"] = cell_texts[2]
            if len(cell_texts) > 3:
                comp["driver_name"] = cell_texts[3]
            if len(cell_texts) > 4:
                comp["trainer_name"] = cell_texts[4]

        return comp

    def parse_markdown_content(self, markdown: str) -> Dict[str, Any]:
        """
        Parse Firecrawl markdown output to extract structured data.
        Firecrawl returns content in markdown format.
        """
        result = {
            "meeting": {},
            "races": [],
            "raw_markdown": markdown[:10000] if markdown else None,
        }

        lines = markdown.split("\n") if markdown else []

        current_race = None
        in_table = False
        table_headers = []
        table_rows = []

        for line in lines:
            line = line.strip()

            # Look for race headers
            race_match = re.match(r"^#+\s*Race\s*(\d+)\s*[:-]?\s*(.*)", line, re.I)
            if race_match:
                # Save previous race if exists
                if current_race and table_rows:
                    current_race["competitors"] = self._parse_markdown_table(
                        table_headers, table_rows
                    )
                    result["races"].append(current_race)

                current_race = {
                    "race_number": int(race_match.group(1)),
                    "race_name": race_match.group(2).strip() or None,
                    "source_id": f"race-{race_match.group(1)}",
                    "competitors": [],
                }
                in_table = False
                table_headers = []
                table_rows = []
                continue

            # Look for meeting info
            if not result["meeting"].get("meeting_name"):
                meeting_match = re.match(r"^#+\s*(.+?)\s+Racing", line, re.I)
                if meeting_match:
                    result["meeting"]["meeting_name"] = line.lstrip("#").strip()
                    result["meeting"]["venue"] = meeting_match.group(1).strip()

            # Parse markdown tables
            if "|" in line:
                cells = [c.strip() for c in line.split("|") if c.strip()]

                # Skip separator lines
                if all(re.match(r"^[-:]+$", c) for c in cells):
                    continue

                if not table_headers:
                    table_headers = cells
                else:
                    table_rows.append(cells)
                in_table = True
            elif in_table and not line:
                # End of table
                if current_race and table_rows:
                    current_race["competitors"] = self._parse_markdown_table(
                        table_headers, table_rows
                    )
                in_table = False
                table_headers = []
                table_rows = []

        # Handle last race
        if current_race:
            if table_rows:
                current_race["competitors"] = self._parse_markdown_table(
                    table_headers, table_rows
                )
            result["races"].append(current_race)

        self.logger.info(
            "Parsed markdown content",
            races_found=len(result["races"]),
            total_competitors=sum(len(r.get("competitors", [])) for r in result["races"]),
        )

        return result

    def _parse_markdown_table(
        self, headers: List[str], rows: List[List[str]]
    ) -> List[Dict[str, Any]]:
        """Parse markdown table rows into competitor dictionaries."""
        competitors = []

        # Normalize headers
        normalized_headers = [h.lower().strip() for h in headers]

        for row in rows:
            comp = self._parse_competitor_row(
                [type("Cell", (), {"get_text": lambda s, strip=True: v})() for v in row],
                normalized_headers,
            )
            if comp.get("horse_name"):
                competitors.append(comp)

        return competitors

