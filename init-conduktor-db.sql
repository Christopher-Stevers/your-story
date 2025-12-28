-- Create Conduktor database if it doesn't exist
-- Note: This only runs on first container initialization
-- If the volume already exists, run this manually or let Conduktor create it

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_database WHERE datname = 'conduktor') THEN
        CREATE DATABASE conduktor;
    END IF;
END
$$;

