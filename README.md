# HRNZ Race Data Crawler

A Python-based web scraper for collecting harness racing data from [Harness Racing New Zealand (HRNZ)](https://www.hrnz.co.nz/). This crawler extracts race meetings, races, and competitor results, storing them in a PostgreSQL database for historical analysis.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Database Schema](#database-schema)
- [Usage](#usage)
- [How It Works](#how-it-works)
- [Cost Optimization](#cost-optimization)
- [Troubleshooting](#troubleshooting)

---

## Overview

This project scrapes harness racing data including:

- **Meetings**: Race meeting/event information (venue, date, conditions)
- **Races**: Individual race details (distance, stake money, race type)
- **Competitors**: Horse, driver, trainer information with finishing results

### What's NOT Scraped (Cost Optimization)

- News articles and posts
- Podcasts and media
- Videos and images
- Social media content
- Advertisements

### Data Storage

All data is stored in a PostgreSQL **bronze schema** following the medallion architecture pattern. Bronze layer contains raw data as-is from the source, preserving both parsed fields and original raw values for future reprocessing.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         HRNZ Website                            │
│                    https://www.hrnz.co.nz                       │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                         Firecrawl API                           │
│              (Web scraping with JS rendering)                   │
│         - Extracts main content only (no ads/nav)               │
│         - Returns markdown format for easy parsing              │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Python Crawler                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   Scraper    │→ │    Parser    │→ │   Database   │          │
│  │ (Firecrawl)  │  │ (Extract)    │  │   (Store)    │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PostgreSQL Database                          │
│                      (Docker Container)                         │
│  ┌────────────────────────────────────────────────────────┐    │
│  │                     bronze schema                       │    │
│  │  ┌──────────┐ ┌────────┐ ┌─────────────┐ ┌──────────┐ │    │
│  │  │ meetings │→│ races  │→│ competitors │ │scrape_log│ │    │
│  │  └──────────┘ └────────┘ └─────────────┘ └──────────┘ │    │
│  └────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

Before you begin, ensure you have:

1. **Docker & Docker Compose** - For running PostgreSQL
   ```bash
   # Check if installed
   docker --version
   docker-compose --version
   ```

2. **Python 3.10+** - For running the scraper
   ```bash
   python3 --version
   ```

3. **Firecrawl API Key** - For web scraping
   - Sign up at [https://firecrawl.dev](https://firecrawl.dev)
   - Get your API key from the dashboard
   - Free tier available with limited credits

---

## Quick Start

### Step 1: Clone and Setup

```bash
# Navigate to project directory
cd /path/to/RaceDataCrawler

# Create Python virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure Environment

```bash
# Copy example environment file
cp env.example .env

# Edit .env with your settings
nano .env  # or use your preferred editor
```

**Required changes in `.env`:**
```bash
# Add your Firecrawl API key (REQUIRED)
FIRECRAWL_API_KEY=fc-your-actual-api-key-here

# Optionally adjust database credentials
POSTGRES_PASSWORD=your-secure-password
```

### Step 3: Start Database

```bash
# Start PostgreSQL container
docker-compose up -d

# Verify it's running
docker-compose ps

# Check logs if needed
docker-compose logs postgres
```

The database will automatically:
- Create the `hrnz_racing` database
- Run all migrations in the `migrations/` folder
- Set up the `bronze` schema with all tables

### Step 4: Run the Crawler

```bash
# Activate virtual environment (if not already)
source venv/bin/activate

# Run daily update (scrapes today only - 1 day)
python main.py

# OR run initial historical load (scrapes last 30 days)
python main.py --initial

# OR scrape a specific date
python main.py --date 2024-01-15
```

---

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `POSTGRES_HOST` | Database host | `localhost` |
| `POSTGRES_PORT` | Database port | `5432` |
| `POSTGRES_USER` | Database user | `hadi` |
| `POSTGRES_PASSWORD` | Database password | `hadi` |
| `POSTGRES_DB` | Database name | `racedatacrawler` |
| `FIRECRAWL_API_KEY` | Your Firecrawl API key | *Required* |
| `HRNZ_BASE_URL` | HRNZ website URL | `https://www.hrnz.co.nz` |
| `INITIAL_SCRAPE_DAYS` | Days to scrape on initial run | `30` |
| `DAILY_SCRAPE_DAYS` | Days to scrape on daily run (1 = today only) | `1` |
| `REQUEST_DELAY_SECONDS` | Delay between requests | `1` |
| `LOG_LEVEL` | Logging level | `INFO` |

---

## Database Schema

### Entity Relationship

```
┌─────────────┐       ┌─────────────┐       ┌───────────────┐
│   meetings  │──1:N──│    races    │──1:N──│  competitors  │
│             │       │             │       │               │
│ id (PK)     │       │ id (PK)     │       │ id (PK)       │
│ source_id   │       │ meeting_id  │       │ race_id (FK)  │
│ meeting_name│       │ source_id   │       │ horse_name    │
│ venue       │       │ race_number │       │ driver_name   │
│ meeting_date│       │ race_name   │       │ trainer_name  │
│ ...         │       │ distance    │       │ finish_pos    │
└─────────────┘       │ ...         │       │ ...           │
                      └─────────────┘       └───────────────┘
```

### Tables

#### `bronze.meetings`
Stores race meeting information (one per venue per day).

| Column | Type | Description |
|--------|------|-------------|
| `id` | SERIAL | Primary key |
| `source_id` | VARCHAR | Unique ID from HRNZ (e.g., "2024-01-15-cambridge") |
| `meeting_name` | VARCHAR | Meeting display name |
| `venue` | VARCHAR | Track/venue name |
| `meeting_date` | DATE | Date of the meeting |
| `meeting_type` | VARCHAR | Type (e.g., "Harness") |
| `track_condition` | VARCHAR | Track conditions |
| `weather` | VARCHAR | Weather conditions |
| `raw_data` | JSONB | Complete raw data for future reference |

#### `bronze.races`
Stores individual race information.

| Column | Type | Description |
|--------|------|-------------|
| `id` | SERIAL | Primary key |
| `meeting_id` | INTEGER | Foreign key to meetings |
| `source_id` | VARCHAR | Unique race ID |
| `race_number` | INTEGER | Race number (1, 2, 3...) |
| `race_name` | VARCHAR | Race name/title |
| `distance_meters` | INTEGER | Distance in meters |
| `stake_money` | DECIMAL | Prize money |
| `race_type` | VARCHAR | Type (e.g., "Mobile Pace") |
| `raw_data` | JSONB | Complete raw data |

#### `bronze.competitors`
Stores horse/competitor information and results.

| Column | Type | Description |
|--------|------|-------------|
| `id` | SERIAL | Primary key |
| `race_id` | INTEGER | Foreign key to races |
| `horse_name` | VARCHAR | Horse name |
| `horse_number` | INTEGER | Barrier/number |
| `driver_name` | VARCHAR | Driver name |
| `trainer_name` | VARCHAR | Trainer name |
| `finish_position` | INTEGER | Finishing position (NULL if scratched) |
| `finishing_time` | VARCHAR | Race time |
| `margin` | VARCHAR | Margin behind winner |
| `starting_price` | DECIMAL | Starting odds |
| `is_scratched` | BOOLEAN | Whether scratched |
| `raw_data` | JSONB | Complete raw data |

#### `bronze.scrape_log`
Tracks scraping operations for monitoring and preventing duplicates.

---

## Usage

### Command Line Options

```bash
# Daily update (scrapes today only - minimizes cost)
python main.py

# Initial historical load (default: last 30 days)
python main.py --initial

# Scrape specific date
python main.py --date 2024-01-15

# Scrape multiple dates
python main.py --date 2024-01-15 --date 2024-01-16

# Dry run (show what would be done)
python main.py --dry-run
python main.py --initial --dry-run
```

### Automated Daily Updates (Cron)

```bash
# Edit crontab
crontab -e

# Add this line to run daily at 6 AM
0 6 * * * cd /path/to/RaceDataCrawler && /path/to/venv/bin/python main.py >> logs/cron.log 2>&1
```

### Accessing the Database

```bash
# Connect via psql
docker exec -it postgres psql -U hadi -d racedatacrawler

# Example queries
SELECT * FROM bronze.meetings ORDER BY meeting_date DESC LIMIT 10;
SELECT * FROM bronze.races WHERE meeting_id = 1;
SELECT * FROM bronze.competitors WHERE race_id = 1 ORDER BY finish_position;
```

---

## How It Works

### 1. Scraping Flow

```
1. Determine date range to scrape
   └─ Initial: Last 30 days (historical backfill)
   └─ Daily: Today only (1 day)

2. For each date:
   └─ FREE CHECK: HTTP request to see if races exist
   └─ If no races → SKIP (0 Firecrawl credits)
   └─ If races exist → Call Firecrawl API (1 credit)
   └─ Firecrawl extracts main content (excludes nav, ads, media)
   └─ Returns markdown-formatted content

3. Parse the content:
   └─ Extract meeting info (venue, conditions)
   └─ Extract race details (number, distance, stake)
   └─ Extract competitors and results

4. Store in PostgreSQL:
   └─ UPSERT pattern (insert or update on conflict)
   └─ Preserve raw data in JSONB columns
   └─ Log scrape operation for tracking
```

### 2. Parser Logic

The parser handles multiple content formats:

- **Markdown tables**: Firecrawl returns content as markdown
- **HTML tables**: Fallback for HTML content
- **Pattern matching**: Extracts race numbers, times, positions

Key parsing functions:
- `parse_date()`: Handles various date formats
- `parse_distance()`: Extracts meters from "2700m", "2,700 metres" etc.
- `parse_position()`: Handles "1", "2", "SCR", "DNF" etc.
- `parse_race_time()`: Converts "2:05.4" to 125.4 seconds

### 3. Database Operations

All operations use UPSERT (INSERT ... ON CONFLICT DO UPDATE):
- Safe for repeated runs
- Updates existing records with new data
- Preserves referential integrity

---

## Cost Optimization

This scraper is designed to minimize Firecrawl API costs:

### 1. Targeted Scraping
- Only scrapes results pages (not news, podcasts, etc.)
- Uses `onlyMainContent: true` to skip headers/footers
- Excludes non-essential HTML tags

### 2. Excluded Elements
```python
excludeTags = [
    "nav", "footer", "header", "aside",
    "script", "style", "iframe",
    "video", "audio", "img", "picture",
    ".social", ".share", ".comments",
    ".sidebar", ".ad", ".podcast", ".news"
]
```

### 3. Smart Race Day Detection
- **FREE pre-check**: Uses `requests` library to check if races exist
- Only calls Firecrawl API when races are actually scheduled
- **0 credits** on days with no races, **1 credit** on race days
- Scrape log tracks successful operations

### 4. Request Delays
- 1-second delay between requests (configurable)
- Respects server resources

### Estimated Firecrawl Usage

| Scenario | Credits Used |
|----------|--------------|
| Daily (no races today) | **0 credits** (free HTTP check) |
| Daily (races today) | **1 credit** |
| Initial load (30 days) | ~15-20 credits (only race days) |

**Cost Optimization**: The scraper first checks if races exist using a FREE HTTP request. Firecrawl is only called when races are actually scheduled (~3-4 days/week in NZ harness racing).

**Monthly estimate**: ~12-16 credits/month (instead of 30).

---

## Troubleshooting

### Database Connection Failed

```bash
# Check if container is running
docker-compose ps

# Check container logs
docker-compose logs postgres

# Restart container
docker-compose restart
```

### Firecrawl API Errors

```
Error: FIRECRAWL_API_KEY is required
```
- Ensure `.env` file exists with valid API key
- Get key from https://firecrawl.dev

```
Error: Rate limit exceeded
```
- Increase `REQUEST_DELAY_SECONDS` in `.env`
- Wait and retry later

### No Data Scraped

1. Check if HRNZ website structure changed
2. Review logs for parsing errors:
   ```bash
   python main.py --date 2024-01-15 2>&1 | grep -i error
   ```
3. Verify date has race results available

### Reset Database

```bash
# Stop container and remove data
docker-compose down -v

# Restart (migrations will run again)
docker-compose up -d
```

---

## Project Structure

```
RaceDataCrawler/
├── docker-compose.yml      # PostgreSQL container definition
├── main.py                 # CLI entry point
├── requirements.txt        # Python dependencies
├── env.example             # Example environment variables
├── init-scripts/           # SQL migration files (auto-run by PostgreSQL)
│   ├── 001_create_bronze_schema.sql
│   ├── 002_create_meetings_table.sql
│   ├── 003_create_races_table.sql
│   ├── 004_create_competitors_table.sql
│   ├── 005_create_scrape_log_table.sql
│   └── 006_create_update_triggers.sql
└── src/                    # Python source code
    ├── __init__.py
    ├── config.py           # Configuration management
    ├── crawler.py          # Main orchestrator
    ├── database.py         # Database operations
    ├── logger.py           # Structured logging
    ├── parser.py           # Content parsing
    └── scraper.py          # Firecrawl integration
```

---

## License

This project is for educational purposes. Please ensure compliance with:
- HRNZ website terms of service
- `robots.txt` guidelines
- Rate limiting and respectful scraping practices

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

For issues or questions, please open a GitHub issue.

