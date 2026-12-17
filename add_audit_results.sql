-- Additional table (the 7th) used to keep the audit result of each completed run.
-- The original six tables (create_tables.sql / seed_data.sql) are not changed.
-- Run this after create_tables.sql:  psql -f add_audit_results.sql

BEGIN;

CREATE TABLE IF NOT EXISTS "AuditResults" (
    "AuditResultID" INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "AuditRunID" INTEGER NOT NULL,
    "EngagementID" VARCHAR(20) NOT NULL,
    "ResultJson" JSONB NOT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "UQ_AuditResults_AuditRunID"
        UNIQUE ("AuditRunID"),

    CONSTRAINT "FK_AuditResults_AuditRuns"
        FOREIGN KEY ("AuditRunID")
        REFERENCES "AuditRuns" ("AuditRunID")
        ON DELETE RESTRICT,

    CONSTRAINT "FK_AuditResults_Engagements"
        FOREIGN KEY ("EngagementID")
        REFERENCES "Engagements" ("EngagementID")
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS "IX_AuditResults_EngagementID_CreatedAt"
    ON "AuditResults" ("EngagementID", "CreatedAt" DESC);

COMMIT;
