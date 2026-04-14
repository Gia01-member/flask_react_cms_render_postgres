import re
from datetime import datetime, timezone
from urllib.parse import urlparse

def normalize_database_url(url: str) -> str:
    if not url:
        return "sqlite:///cms.db"
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url

def slugify(text: str) -> str:
    slug = text.lower().strip()
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"[\s-]+", "-", slug)
    return slug.strip("-") or "post"

def utcnow():
    return datetime.now(timezone.utc)

def parse_iso_datetime(value: str | None):
    if not value:
        return None
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
