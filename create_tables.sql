
BEGIN;

-- 1. Auditors
CREATE TABLE "Auditors" (
    "AuditorID" VARCHAR(20) PRIMARY KEY,
    "AuditorName" VARCHAR(100) NOT NULL,
    "isActive" BOOLEAN NOT NULL DEFAULT TRUE
);

-- 2. Engagements
-- 2. Engagements
CREATE TABLE "Engagements" (
    "EngagementID" VARCHAR(20) PRIMARY KEY,
    "EngagementName" VARCHAR(200) NOT NULL,
    "isActive" BOOLEAN NOT NULL DEFAULT TRUE,
    "ManagerID" VARCHAR(20) NOT NULL,

    CONSTRAINT "FK_Engagements_Manager"
        FOREIGN KEY ("ManagerID")
        REFERENCES "Auditors" ("AuditorID")
        ON DELETE RESTRICT
);

-- 3. AuditorEngagements
CREATE TABLE "AuditorEngagements" (
    "AuditorEngagementID" INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "AuditorID" VARCHAR(20) NOT NULL,
    "EngagementID" VARCHAR(20) NOT NULL,

    CONSTRAINT "UQ_AuditorEngagements"
        UNIQUE ("AuditorID", "EngagementID"),

    CONSTRAINT "FK_AuditorEngagements_Auditors"
        FOREIGN KEY ("AuditorID")
        REFERENCES "Auditors" ("AuditorID")
        ON DELETE RESTRICT,

    CONSTRAINT "FK_AuditorEngagements_Engagements"
        FOREIGN KEY ("EngagementID")
        REFERENCES "Engagements" ("EngagementID")
        ON DELETE RESTRICT
);

-- 4. AuditRuns
CREATE TABLE "AuditRuns" (
    "AuditRunID" INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "AuditorID" VARCHAR(20) NOT NULL,
    "EngagementID" VARCHAR(20) NOT NULL,
    "StartedAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "CompletedAt" TIMESTAMPTZ NULL,
    "Status" VARCHAR(20) NOT NULL DEFAULT 'Running',

    CONSTRAINT "CK_AuditRuns_Status"
        CHECK ("Status" IN ('Running', 'Completed', 'Failed')),

    CONSTRAINT "CK_AuditRuns_CompletedAt"
        CHECK (
            ("Status" = 'Running' AND "CompletedAt" IS NULL)
            OR
            ("Status" IN ('Completed', 'Failed')
             AND "CompletedAt" IS NOT NULL)
        ),

    CONSTRAINT "CK_AuditRuns_Timestamps"
        CHECK (
            "CompletedAt" IS NULL
            OR "CompletedAt" >= "StartedAt"
        ),

    CONSTRAINT "FK_AuditRuns_Auditors"
        FOREIGN KEY ("AuditorID")
        REFERENCES "Auditors" ("AuditorID")
        ON DELETE RESTRICT,

    CONSTRAINT "FK_AuditRuns_Engagements"
        FOREIGN KEY ("EngagementID")
        REFERENCES "Engagements" ("EngagementID")
        ON DELETE RESTRICT,

    CONSTRAINT "FK_AuditRuns_AuditorEngagements"
        FOREIGN KEY ("AuditorID", "EngagementID")
        REFERENCES "AuditorEngagements" ("AuditorID", "EngagementID")
        ON DELETE RESTRICT
);

-- 5. AuditHistory
CREATE TABLE "AuditHistory" (
    "HistoryID" INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "AuditRunID" INTEGER NOT NULL,
    "EventType" VARCHAR(50) NOT NULL,
    "Description" TEXT NOT NULL,
    "CreatedAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "FK_AuditHistory_AuditRuns"
        FOREIGN KEY ("AuditRunID")
        REFERENCES "AuditRuns" ("AuditRunID")
        ON DELETE RESTRICT
);

-- 6. AuditorAccessLogs
CREATE TABLE "AuditorAccessLogs" (
    "AccessLogID" INTEGER
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "AuditorID" VARCHAR(20) NOT NULL,
    "EventType" VARCHAR(50) NOT NULL,
    "AccessedAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "Details" TEXT NULL,

    CONSTRAINT "FK_AuditorAccessLogs_Auditors"
        FOREIGN KEY ("AuditorID")
        REFERENCES "Auditors" ("AuditorID")
        ON DELETE RESTRICT
);

-- 7. EngagementPolicies
CREATE TABLE "EngagementPolicies" (
    "EngagementID" VARCHAR(20) PRIMARY KEY,
    "HrRecordDeadline" TIME NOT NULL,          
    "TicketOpenHours" SMALLINT NOT NULL,       
    "PrivilegedDeadline" TIME NOT NULL,        
    "NormalDeadline" TIME NOT NULL,            
    "UpdatedBy" VARCHAR(20) NOT NULL,
    "UpdatedAt" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
     "StaffBadgeRequired" BOOLEAN NOT NULL DEFAULT FALSE,
    "FingerprintRequired" BOOLEAN NOT NULL DEFAULT FALSE,
    "FaceScanRequired" BOOLEAN NOT NULL DEFAULT FALSE,
   

    CONSTRAINT "CK_EngagementPolicies_TicketOpenHours"
        CHECK ("TicketOpenHours" BETWEEN 1 AND 8),
    CONSTRAINT "CK_EngagementPolicies_Order"
        CHECK ("PrivilegedDeadline" <= "NormalDeadline"),

    CONSTRAINT "FK_EngagementPolicies_Engagements"
        FOREIGN KEY ("EngagementID") REFERENCES "Engagements" ("EngagementID")
        ON DELETE RESTRICT,
    CONSTRAINT "FK_EngagementPolicies_Auditors"
        FOREIGN KEY ("UpdatedBy") REFERENCES "Auditors" ("AuditorID")
        ON DELETE RESTRICT
);

-- Indexes
CREATE INDEX "IX_AuditorEngagements_EngagementID"
    ON "AuditorEngagements" ("EngagementID");

CREATE INDEX "IX_AuditRuns_AuditorID_EngagementID"
    ON "AuditRuns" ("AuditorID", "EngagementID");

CREATE INDEX "IX_AuditRuns_EngagementID_StartedAt"
    ON "AuditRuns" ("EngagementID", "StartedAt" DESC);

CREATE INDEX "IX_AuditHistory_AuditRunID_CreatedAt"
    ON "AuditHistory" ("AuditRunID", "CreatedAt");

CREATE INDEX "IX_AuditorAccessLogs_AuditorID_AccessedAt"
    ON "AuditorAccessLogs" ("AuditorID", "AccessedAt" DESC);

COMMIT;
