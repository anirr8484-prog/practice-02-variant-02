import os

from src.api import create_app
from src.processing import run_converter, test_converter

converter = test_converter if os.environ.get("TEST_MODE") == "1" else run_converter
app = create_app(converter=converter)
