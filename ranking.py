import hashlib
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

# Tunable settings
RELEVANCE_CUTOFF = 20
RELEVANCE_WEIGHT = 0.6
IMPACT_WEIGHT = 0.4
PENALTY_PER_DAY = 2.0
MAX_AGE_PENALTY = 30.0
MAX_AGE_DAYS = 14

def make_id(url: str) -> str:
    return hashlib.sha1((url or "").encode("utf-8")).hexdigest()[:12]


def parse_date(value):
    """Parse RSS-style or ISO dates. Returns an aware datetime or None."""
    if not value:
        return None
    s = str(value).strip()
    dt = None
    try:
        dt = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        pass
    if dt is None:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def rank_score(relevance, impact, published_dt, now=None):
    now = now or datetime.now(timezone.utc)
    base = RELEVANCE_WEIGHT * (relevance or 0) + IMPACT_WEIGHT * (impact or 0)
    penalty = 0.0
    if published_dt:
        age_days = max((now - published_dt).total_seconds() / 86400, 0)
        penalty = min(age_days * PENALTY_PER_DAY, MAX_AGE_PENALTY)
    return round(max(base - penalty, 0), 2)