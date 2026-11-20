import re
from pathlib import Path

APP_FILE = Path(__file__).resolve().parent.parent / "app.py"
FORBIDDEN = re.compile(r"\b(httpx|sqlmodel|sqlite)\b|st\.connection")


def test_ui_does_not_import_http_or_database():
    source = APP_FILE.read_text(encoding="utf-8")
    matches = FORBIDDEN.findall(source)
    assert not matches, f"Forbidden direct transport/DB references in app.py: {matches}"
