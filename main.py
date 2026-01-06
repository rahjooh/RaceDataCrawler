#!/usr/bin/env python3
"""
HRNZ Race Data Crawler - Main Entry Point

This script scrapes harness racing data from https://www.hrnz.co.nz
and stores it in a PostgreSQL database (bronze schema).

Usage:
    python main.py                  # Daily update (today only - minimizes Firecrawl cost)
    python main.py --initial        # Initial historical scrape (last 30 days)
    python main.py --date 2024-01-15  # Scrape specific date

Environment variables required:
    FIRECRAWL_API_KEY - Your Firecrawl API key
    POSTGRES_* - Database connection settings (see env.example)
"""

import argparse
import sys
from datetime import datetime

from src.config import Config
from src.crawler import HRNZCrawler
from src.logger import get_logger

logger = get_logger(__name__)


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="HRNZ Harness Racing Data Crawler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python main.py                      # Daily update (today only - 1 day)
    python main.py --initial            # Initial historical load (30 days)
    python main.py --date 2024-01-15    # Specific date
    python main.py --date 2024-01-15 --date 2024-01-16  # Multiple dates
        """,
    )

    parser.add_argument(
        "--initial",
        action="store_true",
        help="Run initial historical scrape (default: last 30 days)",
    )

    parser.add_argument(
        "--date",
        type=str,
        action="append",
        help="Specific date(s) to scrape (format: YYYY-MM-DD)",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without actually scraping",
    )

    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()

    try:
        # Load configuration
        config = Config.from_env()
        logger.info(
            "Configuration loaded",
            base_url=config.scraper.base_url,
            db_host=config.database.host,
        )

    except ValueError as e:
        logger.error("Configuration error", error=str(e))
        print(f"\nError: {e}")
        print("\nPlease ensure you have:")
        print("  1. Copied env.example to .env")
        print("  2. Set your FIRECRAWL_API_KEY")
        print("\nGet your API key from: https://firecrawl.dev")
        sys.exit(1)

    # Create crawler
    crawler = HRNZCrawler(config)

    if args.dry_run:
        logger.info("Dry run mode - no data will be scraped or stored")
        if args.initial:
            start, end = crawler.scraper.get_date_range_for_scrape(is_initial=True)
            print(f"Would scrape initial historical data: {start} to {end}")
        elif args.date:
            print(f"Would scrape specific dates: {args.date}")
        else:
            start, end = crawler.scraper.get_date_range_for_scrape(is_initial=False)
            print(f"Would scrape daily update: {start} to {end}")
        return

    # Run the crawler
    try:
        if args.date:
            # Scrape specific dates
            for date_str in args.date:
                try:
                    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    crawler.run(specific_date=target_date)
                except ValueError:
                    logger.error("Invalid date format", date=date_str)
                    print(f"Invalid date format: {date_str}. Use YYYY-MM-DD")
        else:
            # Run normal scrape
            crawler.run(is_initial=args.initial)

        logger.info("Crawler finished successfully")

    except KeyboardInterrupt:
        logger.info("Crawler interrupted by user")
        sys.exit(130)

    except Exception as e:
        logger.error("Crawler failed", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()

