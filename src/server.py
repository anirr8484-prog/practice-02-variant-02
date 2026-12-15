import os

from src.api import create_app
from src.database import SQLiteStore
from src.processing import run_converter, test_converter

converter = (
    test_converter if os.environ.get("TEST_MODE") == "1" else run_converter
)
app = create_app(SQLiteStore(os.getenv("DATABASE_PATH", "practice.sqlite")),
                 converter=converter)
