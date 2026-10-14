-- 1) Conversion rate by lead source (best first), sources with 200+ leads
SELECT
  source,
  COUNT(*) AS leads,
  SUM(converted) AS conversions,
  ROUND(1.0 * SUM(converted) / COUNT(*), 4) AS conversion_rate
FROM leads
GROUP BY source
HAVING COUNT(*) >= 200
ORDER BY conversion_rate DESC, leads DESC;

-- 2) Duplicate leads (same crm_record_hash entered twice).
-- Canonical row: prefer lead_id WITHOUT '-B' suffix; then earliest created_at; then lowest lead_id.
-- Schema prevention: UNIQUE(crm_record_hash) on leads (see schema.sql).
WITH ranked AS (
  SELECT
    *,
    ROW_NUMBER() OVER (
      PARTITION BY crm_record_hash
      ORDER BY
        CASE WHEN lead_id LIKE '%-B' THEN 1 ELSE 0 END,
        created_at ASC,
        lead_id ASC
    ) AS rn,
    COUNT(*) OVER (PARTITION BY crm_record_hash) AS n
  FROM leads
  WHERE crm_record_hash IS NOT NULL
)
SELECT *
FROM ranked
WHERE n > 1 AND rn = 1
ORDER BY crm_record_hash;

-- 3) Conversion rate by city after normalizing messy spellings in-query
SELECT
  city_norm AS city,
  COUNT(*) AS leads,
  SUM(converted) AS conversions,
  ROUND(1.0 * SUM(converted) / COUNT(*), 4) AS conversion_rate
FROM (
  SELECT
    converted,
    CASE
      WHEN lower(trim(city)) IN ('isb', 'isl', 'islamabad') THEN 'Islamabad'
      WHEN lower(trim(city)) IN ('rwp', 'pindi', 'rawalpindi') THEN 'Rawalpindi'
      WHEN lower(trim(city)) IN ('khi', 'karachi') THEN 'Karachi'
      WHEN lower(trim(city)) IN ('lhr', 'lahore') THEN 'Lahore'
      WHEN lower(trim(city)) IN ('peshawar', 'pehawar') THEN 'Peshawar'
      WHEN lower(trim(city)) IN ('faisalabad', 'fsd') THEN 'Faisalabad'
      WHEN lower(trim(city)) IN ('multan') THEN 'Multan'
      WHEN lower(trim(city)) IN ('gujranwala') THEN 'Gujranwala'
      WHEN city IS NULL OR trim(city) = '' THEN 'Unknown'
      ELSE upper(substr(trim(city), 1, 1)) || lower(substr(trim(city), 2))
    END AS city_norm
  FROM leads
) t
GROUP BY city_norm
ORDER BY conversion_rate DESC, leads DESC;
