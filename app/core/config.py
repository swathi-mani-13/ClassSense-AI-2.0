"""Application configuration.

All settings are loaded from environment variables when present, falling
back to a local ``.env`` file, and finally to sensible development defaults.
Switch the database to PostgreSQL later by setting ``DATABASE_URL`` to a
PostgreSQL-compatible connection string via environment configuration.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralised application settings backed by pydantic-settings.

    Values are resolved from environment variables first, then a local
    ``.env`` file (see ``.env.example`` for the reference). No production
    secrets are hard-coded here; anything sensitive must be supplied
    externally.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "AI College Attendance Management System"
    APP_VERSION: str = "1.0.0"

    # SQLite is the development default. For PostgreSQL, set:
    #   DATABASE_URL=postgresql+psycopg://user:password@host:port/dbname
    DATABASE_URL: str = "sqlite:///./attendance.db"

    # --- JWT configuration ---
    # These defaults are development-only and insecure. They must be
    # overridden via environment variables / `.env` in any shared or deployed
    # environment. See `.env.example` for placeholder documentation.
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-me"

    # --- Stage 5: student bulk import & face-enrollment foundation ---
    # Root directory (relative to the working directory) for uploaded media.
    MEDIA_DIR: str = "./media"
    # Maximum accepted size for a student reference-photo upload.
    MAX_PHOTO_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    # Maximum accepted size for a bulk-import CSV/XLSX dataset file.
    MAX_IMPORT_FILE_BYTES: int = 10 * 1024 * 1024  # 10 MB
    # How long an import-preview confirmation token stays valid.
    STUDENT_IMPORT_TOKEN_EXPIRE_MINUTES: int = 60

    # --- Stage 6: recognition integration layer ---
    # Confidence threshold (0-100) that separates RECOGNIZED from
    # LOW_CONFIDENCE recognition events. Configurable - never hard-coded.
    RECOGNITION_CONFIDENCE_THRESHOLD: float = 90.0
    # Recognition events for the same student within this many seconds are
    # flagged as duplicates (metadata only; the attendance engine decides).
    RECOGNITION_DUPLICATE_WINDOW_SECONDS: int = 60

    # --- Stage 10: laptop webcam + face recognition foundation ---
    WEBCAM_DEVICE_INDEX: int = 0
    WEBCAM_FRAME_WIDTH: int = 640
    WEBCAM_FRAME_HEIGHT: int = 480
    FACE_RECOGNITION_THRESHOLD: float = 70.0
    RECOGNITION_COOLDOWN_SECONDS: int = 30

    # --- Stage 12: entrance & classroom presence verification ---
    ENTRY_EVENT_COOLDOWN_SECONDS: int = 30
    PRESENCE_EVENT_COOLDOWN_SECONDS: int = 30
    LAST_SEEN_THRESHOLD_SECONDS: int = 300


settings = Settings()
