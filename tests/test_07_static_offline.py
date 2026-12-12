import os
import re
import pytest
from pathlib import Path
from app.config import BASE_DIR


def test_zero_external_network_references():
    """Confirms no http://, https://, external fonts, or external CDNs exist in templates, CSS, or JS."""
    app_dir = BASE_DIR / "app"
    template_files = list((app_dir / "templates").rglob("*.html"))
    static_files = list((app_dir / "static").rglob("*.*"))
    target_files = template_files + [f for f in static_files if f.is_file()]

    url_pattern = re.compile(r"https?://", re.IGNORECASE)

    for file_path in target_files:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        matches = url_pattern.findall(content)
        assert len(matches) == 0, f"External network reference found in {file_path}: {matches}"

        # Ensure no external font or script CDN tags
        assert "fonts.googleapis.com" not in content
        assert "cdnjs.cloudflare.com" not in content
        assert "cdn.jsdelivr.net" not in content
