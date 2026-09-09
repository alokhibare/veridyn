import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.auth_helpers import AUTH_HEADERS


def pytest_configure(config) -> None:
    config.auth_headers = AUTH_HEADERS
