-- Least-Privilege Application Role Setup for PostgreSQL 18 Production
-- Run ONCE as database administrator before setting runtime DATABASE_URL to zippto_app.
-- Replace '<STRONG_APP_PASSWORD>' out-of-band; never commit credentials to Git.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'zippto_app') THEN
        CREATE ROLE zippto_app WITH LOGIN PASSWORD '<STRONG_APP_PASSWORD>' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE zippto_night_owl TO zippto_app;
GRANT USAGE ON SCHEMA public TO zippto_app;

-- Primarily read-only access across analytical tables and views
GRANT SELECT ON ALL TABLES IN SCHEMA public TO zippto_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO zippto_app;

-- Controlled write access strictly for assistant audit / feedback or loader tracking if shared
GRANT INSERT, UPDATE ON TABLE ingestion_runs, data_quality_audit, data_load_audit TO zippto_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO zippto_app;
