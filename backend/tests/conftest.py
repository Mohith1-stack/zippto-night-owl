from app.core.config import settings

# Automated local development/CI test suite explicitly enables the local SQLite analytical warehouse
# when PostgreSQL credentials are absent, and disables rate limiting unless tested explicitly.
if not settings.is_production:
    settings.ALLOW_SQLITE_FALLBACK = True
settings.RATE_LIMIT_ENABLED = False
