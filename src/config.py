"""Configuration management for HRNZ scraper."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass(frozen=True)
class DatabaseConfig:
    """PostgreSQL database configuration."""
    host: str
    port: int
    user: str
    password: str
    database: str
    schema: str = "bronze"

    @property
    def connection_string(self) -> str:
        """Return psycopg2 connection string."""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"

    @classmethod
    def from_env(cls) -> "DatabaseConfig":
        """Create config from environment variables."""
        return cls(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            user=os.getenv("POSTGRES_USER", "hadi"),
            password=os.getenv("POSTGRES_PASSWORD", "hadi"),
            database=os.getenv("POSTGRES_DB", "racedatacrawler"),
        )


@dataclass(frozen=True)
class ScraperConfig:
    """Scraper configuration."""
    firecrawl_api_key: str
    base_url: str
    initial_scrape_days: int
    daily_scrape_days: int
    request_delay_seconds: float
    log_level: str

    @classmethod
    def from_env(cls) -> "ScraperConfig":
        """Create config from environment variables."""
        api_key = os.getenv("FIRECRAWL_API_KEY", "")
        if not api_key or api_key == "your_firecrawl_api_key_here":
            raise ValueError(
                "FIRECRAWL_API_KEY is required. "
                "Get your API key from https://firecrawl.dev"
            )

        return cls(
            firecrawl_api_key=api_key,
            base_url=os.getenv("HRNZ_BASE_URL", "https://www.hrnz.co.nz"),
            initial_scrape_days=int(os.getenv("INITIAL_SCRAPE_DAYS", "30")),
            daily_scrape_days=int(os.getenv("DAILY_SCRAPE_DAYS", "1")),
            request_delay_seconds=float(os.getenv("REQUEST_DELAY_SECONDS", "1")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )


@dataclass(frozen=True)
class Config:
    """Main configuration container."""
    database: DatabaseConfig
    scraper: ScraperConfig

    @classmethod
    def from_env(cls) -> "Config":
        """Create complete config from environment."""
        return cls(
            database=DatabaseConfig.from_env(),
            scraper=ScraperConfig.from_env(),
        )

