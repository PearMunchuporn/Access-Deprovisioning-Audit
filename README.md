# Overall Project


**<h2>About Project</h2>**

This project focuses on Information Technology General Controls (ITGC) and uses a rule-based approach to audit the deprovisioning of Identity and Access Management (IAM) accounts for terminated employees.

The project supposed to be auditing firm which audit client companies for ITGC 

The system evaluates account deprovisioning results as **Pass, Fail, or Review**, with flags assigned based on specific conditions. It also generates audit findings when evidence related to employee account revocation is inconsistent.

The LLM will be implemented when read ticket closure note that identify system **VPN, Email, SSO (Single Sign-On), Active Directory (AD).** 
Result from LLM will be compared with the ruled-based.

**<h2>Project Limitations and Disclaimer</h2>**

<ul>

<li>This project aim for creating profolio only not implemented on the real production.</li>
<br>

<li>This project can run audit when upload specified format files with artificial data only</li>

<br>

<li>This project can run audit when upload specified format SQL files with artificial data.</li>

<br>

<li>This project imitates access authorization by session which supposed this company has own authorization system for employees then have no registration system.
</li>

<br>

<li>Due to the project determine required columns input files then cannot be implemented the real job.</li>

</ul>


**<h2>Folder Structure</h2>**

```
└── ITGC_Audit/
    ├── .env
    ├── add_audit_results.sql
    ├── create_tables.sql
    ├── docker-compose.yaml
    ├── README.md
    ├── requirements.txt
    ├── seed_data.sql
    ├── Sample_Data/
    ├── frontend/
    │   ├── .env
    │   ├── index.html
    │   ├── README.md
    │   └── src/
    │       ├── App.tsx
    │       ├── index.css
    │       ├── main.tsx
    │       ├── types/
    │       │   └── audit.ts
    │       ├── services/
    │       │   └── auditApi.ts
    │       ├── pages/
    │       │   ├── AccountDeprovisioning.tsx
    │       │   ├── AuditHistory.tsx
    │       │   ├── Dashboard.tsx
    │       │   ├── EmployeeAudit.tsx
    │       │   ├── EngagementResult.tsx
    │       │   ├── EvidenceFindings.tsx
    │       │   ├── Reports.tsx
    │       │   └── UploadFiles.tsx
    │       └── components/
    │           ├── layout/
    │           │   ├── MainLayout.tsx
    │           │   └── Sidebar.tsx
    │           ├── dashboard/
    │           │   ├── AuditCharts.tsx
    │           │   └── SummaryCards.tsx
    │           └── common/
    │               ├── DataTable.tsx
    │               └── StatusBadge.tsx
    └── backend/
        ├── test/
        │   ├── conftest.py
        │   ├── test_data_loader.py
        │   ├── test_deprovisioning.py
        │   ├── test_deprovisioning_edge_cases.py
        │   ├── test_evidence_consistency.py
        │   ├── test_evidence_findings_edge_cases.py
        │   └── test_ticket_note_interpreter.py
        └── src/
            ├── api.py
            ├── db.py
            ├── main.py
            ├── session_auth.py
            └── audit_engine/
                ├── assessment_access_disabled.py
                ├── consolidated_audit_report.py
                ├── data_loader.py
                ├── evidence_consistency_checker.py
                ├── final_summary.py
                ├── finding_explainer.py
                ├── LLMservice.py
                ├── thai_time.py
                └── ticket_note_interpreter.py
```


**<h2>Frontend Pages & Functions</h2>**

```
    │       ├── ├──AccountDeprovisioning.tsx // Account deprovisioning
    │       │   ├── AuditHistory.tsx  // Audit History 
    │       │   ├── Dashboard.tsx // Dashboard
    │       │   ├── EmployeeAudit.tsx  // Employee Audit
    │       │   ├── EngagementResult.tsx //Engagement Result
    │       │   ├── EvidenceFindings.tsx // Evidence & Findings
    │       │   ├── Reports.tsx // Reports
    │       │   └── UploadFiles.tsx // Upload

```

1. **Upload** - Upload required 4 files (csv, xlxs, xls) to run audit.

2. **Dashboard** - Display Result from auditing employee account deprovisioning across.in-scope systems **"Pass" "Fail" "Review"**

3. **Employee Audit** - Result of account deprovision for all systems of employees.

4. **Account deprovisioning** - Result of the audit on account deprovisioning within deadline or review with conditions.

5. **Evidence & Findings** - Display findings when inconsistency of edvidences were found.

6. **Reports** - Generated reports based on the audit results (4 files).

7. **Audit History** - History of audit runs that displayed only auditor accessing page.

8. **Engagement Result** - List of engagements with audit results that display engagement belongs to auditor.
   

**<h2>Files Input Meaning & Definition</h2>**

There are required 4 files to run audit.

Suppose that we (audit firm got files from client) then every file has EngamentId Engagement Name .


| Row | Content |
|---|---|
| 1 | `EngagementId`  - wording "EngagementId"  (A1) | Engagement ID \ Client Identified Code (B1) | Client name (C1) |
| 2 | Column headers |
| 3+ | Data |


1. Staff Termination Register - Record termination of staff
   
   <i>Required Columns </i>

   
| Column | Description |
|---|---|
| `hr_record_id` | Identifies the record |
| `employee_id` | Employee code |
| `employee_name` | Employee name |
| `termination_effective_at` | The date termination takes effect (after this day the staff member is inactive) |
| `last_working_day` | The staff member's last working day. It can be the same as the termination date or before it (e.g. staff can use annual leave until the termination date and return the company's assets on the last working day) |

 
2. IT Action Tickets - Ticket account deprovisioning is created by IT
   
   <i>Required Columns </i>

| Column | Description |
|---|---|
| `ticket_id` |  Ticket identification |
| `employee_id` | Employee code |
| `employee_name` | Employee name |
| `hr_record_id` | HR record the ticket refers to (must match the Staff Termination Register) |
| `ticket_type` | Type of ticket (e.g. Employee Termination) |
| `ticket_status` | Status of the ticket (e.g. Closed) |
| `completed_at` | Date and time the ticket was closed |
| `closure_note` | What IT wrote about the work done (read to find which systems were disabled) |


3. IAM Events - Refers to account  VPN, Email ,(Single Sign-On), Active Directory (AD) 

<i>Required Columns </i>

| Column | Description |
|---|---|
| `event_id` | Identifies the event |
| `employee_id` | Employee code whose account was disabled |
| `account_id` | Employee's account name |
| `system` | System of employee which used to be accessed and authorized `Email`, `SSO`, `Active Directory` or `VPN` |
| `action` | Action taken (e.g. Disable) |
| `event_timestamp` | Date and time of the action (used to check timing) |
| `event_status` | Status of the event `Success` or `Failed` (only Success counts) |
| `ticket_id` | Ticket that requested the action (blank means no ticket) |


4. Account Inventory - Refer inventory (employee's account) status of snapshot was last changed, it could be active or disabled for snapshot time

<i>Required Columns </i>

| Column | Description |
|---|---|
| `inventory_id` | Identifies the inventory row |
| `employee_id` |  Employee's account name |
| `employee_name` | Employee name |
| `system` | System of employee which used to be accessed and authorized `Email`, `SSO`, `Active Directory` or `VPN` |
| `account_id` |  Employee's account name  |
| `account_status` | `Active` or `Disabled` at the time of the snapshot |
| `last_updated_at` | Date and time the account was last changed |
| `snapshot_at` | Date and time the inventory was exported by IT or HR |


**<h2>Databases Design</h2>**

Supposed to be Auditing Firm Who audit the clients (Enagement refers to client)

This project has 7 tables 

1. Auditors table - Auditor staff for our company

| Column | Type | Constraints | Description |
|---|---|---|---|
| AuditorID | VARCHAR(20) | PK | Auditor identication (Staff Code) |
| AuditorName | VARCHAR(100) | NOT NULL | Auditor's name |
| isActive | BOOLEAN | NOT NULL, default TRUE | Inactive auditors are denied access |

<br>

2. Engagement - client who hire this company to audit them

| Column | Type | Constraints | Description |
|---|---|---|---|
| EngagementID | VARCHAR(20) | PK | Client identification Code |
| EngagementName | VARCHAR(200) | NOT NULL | Client name |
| isActive | BOOLEAN | NOT NULL, default TRUE | This company still hire this firm, If inactive means company does not hire this firm anymore |
<br>

3. AuditorEngagements - Refers to engagement which assinged to auditor
   
| Column | Type | Constraints | Description |
|---|---|---|---|
| AuditorEngagementID | INTEGER | PK, identity | Row ID |
| AuditorID | VARCHAR(20) | NOT NULL, FK → Auditors | Assigned auditor |
| EngagementID | VARCHAR(20) | NOT NULL, FK → Engagements | Assigned engagement |

UNIQUE (AuditorID, EngagementID)
<br>

4. AuditRuns - Store the enagement running logs which has been ran by auditor
   
| Column | Type | Constraints | Description |
|---|---|---|---|
| AuditRunID | INTEGER | PK, identity | Run ID |
| AuditorID | VARCHAR(20) | NOT NULL, FK → Auditors | Auditor who ran it |
| EngagementID | VARCHAR(20) | NOT NULL, FK → Engagements | Which engagement has been ran |
| StartedAt | TIMESTAMPTZ | NOT NULL, default now | Start time |
| CompletedAt | TIMESTAMPTZ | NULL | Empty while running |
| Status | VARCHAR(20) | NOT NULL, default 'Running' | Running \| Completed \| Failed |


FK (AuditorID, EngagementID) → AuditorEngagements: an auditor can only audit assigned engagements.

<br>

5. AuditHistory - Refers to history of engagement files which have been run and will be displayed result of audting on Audit History fronend.

   
| Column | Type | Constraints | Description |
|---|---|---|---|
| HistoryID | INTEGER | PK, identity | Row ID |
| AuditRunID | INTEGER | NOT NULL, FK → AuditRuns | Related run |
| EventType | VARCHAR(50) | NOT NULL | RunStarted \| RunCompleted \| RunFailed |
| Description | TEXT | NOT NULL | Display result of auditing |
| CreatedAt | TIMESTAMPTZ | NOT NULL, default now | When it happened |

<br>

6. AuditorAccessLogs - Store access and action logs of auditor who access page also action e.g. run audit, view engagement, upload files.
   
| Column | Type | Constraints | Description |
|---|---|---|---|
| AccessLogID | INTEGER | PK, identity | Row ID |
| AuditorID | VARCHAR(20) | NOT NULL, FK → Auditors | Auditor access this web app |
| EventType | VARCHAR(50) | NOT NULL | Refer acion of auditor → ViewEngagement \| UploadValidated \| AccessDenied |
| AccessedAt | TIMESTAMPTZ | NOT NULL, default now | When |
| Details | TEXT | NULL | Extra information |

<br>

7. AuditResults - Refers to result of auditing (Pass/Fail/Review) or any findings in json format.
   
| Column | Type | Constraints | Description |
|---|---|---|---|
| AuditResultID | INTEGER | PK, identity | Row ID |
| AuditRunID | INTEGER | NOT NULL, UNIQUE, FK → AuditRuns | One result per run |
| EngagementID | VARCHAR(20) | NOT NULL, FK → Engagements | Engagement has been ran |
| ResultJson | JSONB | NOT NULL | Full audit result shown in the browser |
| CreatedAt | TIMESTAMPTZ | NOT NULL, default now | When it was saved |

**<h2>Database Diagrams</h2>**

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


**<h2>Application Flow</h2>**

```mermaid
%%{init: {"fontFamily": "Arial", "themeVariables": {"fontFamily": "Arial"}, "flowchart": {"htmlLabels": false}}}%%
flowchart TB
    FE(["Frontend<br/>React + TypeScript + Vite"])

    AUTH["Session check<br/>AuditorID → active auditor?"]
    OK(["Access granted<br/>see assigned engagements"])

    UP["Upload Files page<br/>4 files"]
    VAL["Data validation<br/>Required columns, Audit who belongs engagement, Active Enagement"]
    UPOK(["Upload success"])

    RUN["Run Audit"]

    subgraph LOGIC["Audit logic (rule-based)"]
        direction TB
        NOTE["Read ticket closure notes<br/>rules decide completed systems"]
        LLM{{"Ollama LLM (optional)<br/>summary only"}}
        DEP["Deprovisioning timing<br/>Pass / Fail / Review"]
        EVI["Evidence checks, If not consistency findings will be added<br/>"]
        FIN["Final summary<br/>Pass: disabled by end of last working day, evidence consistent<br/>Fail: not disabled by end of last working day<br/>Review: Pass with findings, or evidence unclear"]

        NOTE -.->|if note names systems| LLM
        NOTE --> DEP --> EVI --> FIN
    end

    DB[("PostgreSQL<br/>AuditRuns · AuditHistory · AuditResults")]
    RES(["Audit result (JSON)<br/>Dashboard · Findings · Reports"])
    CSV["Download CSV<br/>built in the browser"]

    FE --> AUTH
    AUTH -->|request| BE1[["FastAPI backend"]]
    BE1 -->|response| OK
    OK --> UP
    UP -->|request| BE2[["FastAPI backend"]]
    BE2 --> VAL
    VAL -->|response| UPOK
    UPOK --> RUN
    RUN -->|request| BE3[["FastAPI backend"]]
    BE3 --> LOGIC
    LOGIC --> DB
    DB -->|response| RES
    RES --> CSV

    classDef ui fill:#eef2ff,stroke:#6366f1,color:#312e81
    classDef api fill:#f5f3ff,stroke:#8b5cf6,color:#4c1d95
    classDef check fill:#fff7ed,stroke:#f59e0b,color:#78350f
    classDef ok fill:#ecfdf5,stroke:#10b981,color:#064e3b
    classDef rule fill:#f0f9ff,stroke:#0ea5e9,color:#0c4a6e
    classDef ai fill:#fff1f2,stroke:#f43f5e,color:#881337,stroke-dasharray:5 4
    classDef store fill:#f8fafc,stroke:#64748b,color:#1e293b

    class FE,UP,RUN,CSV ui
    class BE1,BE2,BE3 api
    class AUTH,VAL check
    class OK,UPOK ok
    class NOTE,DEP,EVI,FIN rule
    class LLM ai
    class DB,RES store

    style LOGIC fill:#f8fafc,stroke:#0ea5e9,stroke-width:1px,color:#0c4a6e
```
**<h2>Audit Result Status and Audit Flag Explaination</h2>**

When run audit, result will be displayed on Dashboard, Employee Audit Result, Account Deprovisioning page.


| Status | Audit Flag | Meaning | Condition | Disabled Time | Deadline | 
|----------|---|---|------| ------| ----- |
| Pass ✅ |  -  | When employee's account was disabled within 24 hours of last working day for who (was) terminated at working day. | Last Working Day = Termination Day |  Last Working Day **<i>Same As</i>**  Termination Day | Last Working Day or Termination Day | 
| Pass  ✅ | 	Disabled Before Termination | When employee's account was disabled within 24 hours of last working day but before the real termination day <i>**(e.g. This staff took annual leaves until the termination day but required to return company's asset (laptop, mobile phone) at the last working day. )**</i> | Last Working Day Before Termination Day | Last Working Day **<i>Before</i>** Deadline | Last Working Day |
| Review ⚠️ |  Disabled Before Last Working Day  | When employee's account was disabled **<i>Before</i>** last working day | Diabled Day **<i>Before</i>** Deadline |  **<i>Before</i>** Last Working Day | Last Working Day |
|Fail ❌ | - | When employee's account was disabled **<i>After</i>** Termination day | Disabled Day <i>**After**</i> Termination Day | **<i>After</i>** Termination Day  |Termination Day |
|Fail ❌ | Disabled After Last Working Day | When employee's account was disabled **<i>After</i>** last working day | Disabled Day <i>**After**</i> Last Working Day | **<i>After</i>** Last Working Day | Last Working Day |



**<h2>Audit Result Findings Explaination</h2>**

When evidence is not consistency findings will be added to review information.

There are 14 findings.



 <ins>Ticket ↔ HR register</ins>

 2 Findings

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Ticket HR Record Mismatch  | ```hr_record_id``` of Staff Termination Register of this employee not match with ```hr_record_id``` IT Ticket  | 
 | 2. | Ticket Evidence Missing |  No ticket in IT Action Tickets for employee ```employee_id```  | 


  <ins>IAM event ↔ IT Ticket</ins>

  4 Findings
  
 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. |  IAM Event Without Ticket |  IT Ticket ```ticket_id```  not found in IAM Event | 
 | 2. |  IAM Ticket Missing | ```ticket_id```  found in IAM Event  ```event_id``` but not found in IT Ticket file  | 
 | 3. | IAM Ticket Employee Mismatch |  ```ticket_id``` in IAM Event refers to wrong employee | 
 | 4. | Ticket IAM Timestamp Mismatch | The ticket from  IT Ticket was closed ```ticket_status``` before event timestamp ```event_timestamp``` (Success & Disabled Status) |
 
 
 <ins>IAM Inventory ↔ IAM Event</ins>

 3 Findings

   
 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. |  Inventory Disabled Before IAM Disable | Sanpshot time in IAM Inventory ```snapshot_at```  and ```account_status``` was disabled **<i>Before</i>** IAM Event time stamp  ```event_timestamp``` | 
 | 2. |  Inventory Disabled Without Successful IAM Disable  | IAM Eventory found this ```system``` was diabled at snapshot time   ```snapshot_at```  but in IAM Event the ```system``` status **<i>Fail</i>** or has no row for this system account | 
 | 3. | IAM Disabled but Inventory Active  | IAM Inventory snapshot for this account status still **<i>Active</i>** but IAM Event identified this accound had been disabled | 


 <ins>Closure note ↔ IAM event <ins>

 The closure note is written by IT then check with other files (IAM Event, IAM Inventory)
 

 5 Findings

 | No | Findings|Meaning | Related files | 
|---|---|---|----|
| 1. | Ticket Note IAM Mismatch | The note was written not same as IAM Event that identified which systems were disabled **<i>(e.g. All four accounts (Email, VPN, SSO, AD) disabled but in IAM Event just 2 disableds systems are found</i>**  | IAM Event & IT Ticket |
| 2.  |  Ticket Note Completion Not Confirmed |The note mentions a system but does not confirm it is done (e.g. "not yet", "pending", "except")  |   IAM Event & IT Ticket | 
| 3.  |  Ticket Note Requires Verification | The note says further verification is required |  IAM Event & IT Ticket & IAM Inventory | 
| 4. | Ticket Note Insufficient Detail  |The note has not inform the system(s) was/were disabled (e.g. "Done as requested.")| 
| 5. | Ticket Interpretation Invalid  |The note reader returned unreadable data (JSON file) - not come from uploading | 




