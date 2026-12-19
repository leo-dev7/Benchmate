from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
APP_DIR = BACKEND_DIR / "app"
DATA_DIR = APP_DIR / "data"
BOARDS_DIR = DATA_DIR / "boards"
MICRO_TESTS_DIR = DATA_DIR / "micro_tests"
SEED_INVENTORY_PATH = DATA_DIR / "seed_inventory.json"

ARDUINO_LOCAL_DIR = PROJECT_ROOT / ".arduino-local"
ARDUINO_CONFIG_FILE = ARDUINO_LOCAL_DIR / "arduino-cli.yaml"
ARDUINO_DATA_DIR = ARDUINO_LOCAL_DIR / "data"
ARDUINO_DOWNLOADS_DIR = ARDUINO_LOCAL_DIR / "downloads"
ARDUINO_USER_DIR = ARDUINO_LOCAL_DIR / "user"
ARDUINO_BUILDS_DIR = ARDUINO_LOCAL_DIR / "builds"
TOOLS_ARDUINO_DIR = PROJECT_ROOT / "tools" / "arduino-cli"

DATABASE_PATH = BACKEND_DIR / "benchmate.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    benchmate_backend_host: str = "127.0.0.1"
    benchmate_backend_port: int = 8000
    benchmate_frontend_port: int = 5173


settings = Settings()
