from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Vently API"
    app_version: str = "0.1.0"
    debug: bool = False
    database_url: str

    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # false = Chromium window opens on this machine (local use)
    # true = no window (docker / servers)
    playwright_headless: bool = False

    # application URLs pointing to localhost/private IPs are blocked
    # unless this is true (only for local testing)
    allow_local_application_urls: bool = False

    # jobs scoring below this cannot be prepared unless force=true
    # (0 = no minimum)
    min_apply_score: float = 0.0

    # company career boards to read when discovering jobs
    # greenhouse: the token in boards.greenhouse.io/<token>
    # lever: the name in jobs.lever.co/<name>
    greenhouse_boards: str = ""
    lever_sites: str = ""

    # each new job is analysed with Gemini, so a board is capped
    max_jobs_per_source: int = 50

    # comma separated list, e.g. http://localhost:3000,http://localhost:5173
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def greenhouse_board_list(self) -> list[str]:
        return [x.strip() for x in self.greenhouse_boards.split(",") if x.strip()]

    @property
    def lever_site_list(self) -> list[str]:
        return [x.strip() for x in self.lever_sites.split(",") if x.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()