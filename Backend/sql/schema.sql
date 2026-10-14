-- Minimal CRM table for leads.csv
CREATE TABLE leads (
  lead_id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,          -- ISO datetime
  source TEXT,
  city TEXT,
  area TEXT,
  property_type TEXT,
  budget_pkr_lac REAL,
  bedrooms REAL,
  first_response_minutes REAL,
  calls_made INTEGER,
  total_call_seconds REAL,
  whatsapp_replies INTEGER,
  site_visits INTEGER,
  agent_experience_years REAL,
  is_overseas INTEGER NOT NULL DEFAULT 0,
  referred_by_existing_client INTEGER NOT NULL DEFAULT 0,
  has_financing_approved INTEGER NOT NULL DEFAULT 0,
  token_amount_received_pkr REAL,
  crm_record_hash TEXT,
  converted INTEGER NOT NULL DEFAULT 0,
  -- Prevent re-entry of the same CRM person/record by two agents:
  UNIQUE (crm_record_hash)
);

CREATE INDEX idx_leads_source ON leads(source);
CREATE INDEX idx_leads_created ON leads(created_at);
CREATE INDEX idx_leads_city ON leads(city);
