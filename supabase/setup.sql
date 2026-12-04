-- KU Connect - Supabase Database & Storage Initialization Script
-- Run this once in your Supabase Project -> SQL Editor before deploying Django.
-- Django manages all application tables and indexes via:
--   USE_DIRECT_DB=True python manage.py migrate --no-input

-- 1. Enable useful PostgreSQL extensions in Supabase
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 2. Create the public media Storage bucket for student avatars & chat attachments
INSERT INTO storage.buckets (id, name, public)
VALUES ('ku-connect-media', 'ku-connect-media', true)
ON CONFLICT (id) DO UPDATE SET public = EXCLUDED.public;

-- 3. Allow public read access to uploaded media objects (Django backend handles writes via S3 keys)
DROP POLICY IF EXISTS "Public read ku-connect-media" ON storage.objects;
CREATE POLICY "Public read ku-connect-media"
ON storage.objects
FOR SELECT
USING (bucket_id = 'ku-connect-media');
