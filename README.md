**<h1>Overall Project</h1>**


**<h2>About Project</h2>**

This project focuses on Information Technology General Controls (ITGC) and uses a rule-based approach to audit the deprovisioning of Identity and Access Management (IAM) accounts for terminated employees.

The project supposed to be auditing firm which audit client companies for ITGC 

The system evaluates account deprovisioning results as **Pass, Fail, or Review**, with flags assigned based on specific conditions. It also generates audit findings when evidence related to employee account revocation is inconsistent.

The LLM will be implemented when read ticket closure note that identify system **VPN, Email, SSO (Single Sign-On), Active Directory (AD).** 
Result from LLM will be compared with the ruled-based

**<h2>Project Limitations and Disclaimer</h2>**

<ul>

<li>This project aim for creating profolio only not implemented on the real production</li>
<br>

<li>This project can run audit when upload specified format files with artificial data only</li>

<br>

<li>This project can run audit when upload specified format SQL files with artificial data</li>

<br>

<li>This project imitates access authorization by session which supposed this company has own authorization system for employees then have no registration system
</li>

<br>

<li>Due to the project determine required columns input files then cannot be implemented the real job</li>

</ul>



## Database Design

```mermaid
erDiagram
    Auditors ||--o{ AuditorEngagements : "assigned to"
    Engagements ||--o{ AuditorEngagements : "has auditors"
    Auditors ||--o{ AuditRuns : runs
    Engagements ||--o{ AuditRuns : "audited in"
    AuditorEngagements ||--o{ AuditRuns : "allows (AuditorID, EngagementID)"
    AuditRuns ||--o{ AuditHistory : logs
    AuditRuns ||--o| AuditResults : "saves result"
    Engagements ||--o{ AuditResults : "has results"
    Auditors ||--o{ AuditorAccessLogs : "access logged"

    Auditors {
        varchar AuditorID PK
        varchar AuditorName
        boolean isActive
    }

    Engagements {
        varchar EngagementID PK
        varchar EngagementName
        boolean isActive
    }

    AuditorEngagements {
        integer AuditorEngagementID PK
        varchar AuditorID FK "UNIQUE with EngagementID"
        varchar EngagementID FK
    }

    AuditRuns {
        integer AuditRunID PK
        varchar AuditorID FK
        varchar EngagementID FK
        timestamptz StartedAt
        timestamptz CompletedAt "NULL while Running"
        varchar Status "Running | Completed | Failed"
    }

    AuditHistory {
        integer HistoryID PK
        integer AuditRunID FK
        varchar EventType
        text Description
        timestamptz CreatedAt
    }

    AuditorAccessLogs {
        integer AccessLogID PK
        varchar AuditorID FK
        varchar EventType
        timestamptz AccessedAt
        text Details "nullable"
    }

    AuditResults {
        integer AuditResultID PK
        integer AuditRunID FK, UK "one result per run"
        varchar EngagementID FK
        jsonb ResultJson
        timestamptz CreatedAt
    }
```
