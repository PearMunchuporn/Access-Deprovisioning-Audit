# Overall Project


**<h2>About Project</h2>**

This project focuses on Information Technology General Controls (ITGC) and uses a rule-based approach to audit the deprovisioning of Identity and Access Management (IAM) accounts for terminated employees.

The project supposed to be auditing firm which audit client companies for ITGC 

The system evaluates account deprovisioning results as **Pass, Fail, or Review**, with flags assigned based on specific conditions. It also generates audit findings when evidence related to employee account revocation is inconsistent.

The LLM will be implemented when read ticket closure note when disabled systems not verified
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
└── ITCG_Audit/
    ├── .env
    ├── .gitignore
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
    │       │   ├── CompanyPolicy.tsx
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
    │               ├── DrillBar.tsx
    │               └── StatusBadge.tsx
    └── backend/
        ├── test/
        │   ├── conftest.py
        │   ├── test_company_policies.py
        │   ├── test_data_loader.py
        │   ├── test_deprovisioning.py
        │   ├── test_deprovisioning_edge_cases.py
        │   ├── test_evidence_consistency.py
        │   ├── test_evidence_findings_edge_cases.py
        │   ├── test_policy_deadline.py
        │   └── test_ticket_note_interpreter.py
        └── src/
            ├── api.py
            ├── db.py
            ├── main.py
            ├── session_auth.py
            ├── images/
            │   └── IT Addit DB.png
            └── audit_engine/
                ├── assessment_access_disabled.py
                ├── consolidated_audit_report.py
                ├── data_loader.py
                ├── evidence_consistency_checker.py
                ├── final_summary.py
                ├── finding_explainer.py
                ├── LLMservice.py
                ├── row_lookup.py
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
    │       │   ├── CompanyPolicy.tsx // company Policy

```

1. **Upload** - Upload required 4 files (csv, xlxs, xls) to run audit.

2. **Dashboard** - Display Result from auditing employee account deprovisioning with status **"Pass" "Fail" "Review"** and granted systems, account type **Normal** **Privileged**

3. **Employee Audit** - Result of account deprovision for all systems of employees.

4. **Account deprovisioning** - Result of the audit on account deprovisioning within deadline or review with conditions.

5. **Evidence & Findings** - Display findings when inconsistency of edvidences were found by findings topic.

6. **Reports** - Generated reports based on the audit results (4 files).

7. **Audit History** - History of audit runs that displayed only auditor accessing page.

8. **Engagement Result** - List of engagements with audit results that display engagement belongs to auditor.
9. **Company Policy** - Set company policy about deprovisioning account (every company has own policy) and only engagement's manager can set policy
   

**<h2>Files Input Meaning & Definition</h2>**

There are required 4 files to run audit.

Suppose that we (audit firm got files from client) then every file has EngamentId Engagement Name.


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
| `termination_effective_at` | The date termination will be effective (after this day the staff member is inactive) |
| `last_working_day` | The staff member's last working day. It can be the same as the termination date or before it (e.g. staff can use annual leave until the termination date and return the company's assets on the last working day) |
| `department` | Employee's department |
| `position`  | Employee's position | 
| `hr_submitted_at` | Timestamp of HR who register employee termination |
| `hr_submitted_by_id`| HR's employee code |
| `hr_submitted_by_name`| Name of HR who register employee termination |
| `exception_approved_by_id`| Employee's code of someone who can approve when later of deprovision (after deadline) |
| `exception_approved_by_name`| Employee's name of someone who can approve when later of deprovision (after deadline)|
| `exception_approved_position`| Position name of someone who can approve when later of deprovision, required to be manager up |
| `exception_approved_at`       | Date and time the late disable was approved (must be before the policy deadline)            |
| `exception_until`             |  Latest date and time the accounts may be disabled under this approval  |

 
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
| `created_at`      |  Date and time the ticket was opened     |
| `created_by_id`   |  Employee code of the IT (Service Desk) staff who opened the ticket   |
| `created_by_name` |  Name of the IT (Service Desk) staff who opened the ticket      |
| `closed_by_id`    |  Employee code of the IT (Service Desk) staff who closed the ticket    |
| `closed_by_name`  |  Name of the IT (Service Desk) staff who closed the ticket      |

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
| `performed_by_id`   | Employee code of the person who did the action         |
| `performed_by_name` | Name of employee who did the action       |

4. Account Inventory - Refer inventory (employee's account) status of snapshot was last changed, it could be active or disabled for snapshot time (real account disprovissioning)

<i>Required Columns </i>

| Column | Description |
|---|---|
| `inventory_id` | Identifies the inventory row |
| `employee_id` |  Employee's account name |
| `employee_name` | Employee name |
| `system` | System of employee which used to be accessed and authorized defualt by `Email`, `SSO`, `Active Directory` and `VPN` and depends on employee's job position **<i>(e.g. If work as programmer, can access `Github` and  `SQL Server ` '</i>** |
| `account_id` |  Employee's account name  |
| `account_status` | `Active` or `Disabled` at the time of the snapshot |
| `last_updated_at` | Date and time the account was last changed |
| `snapshot_at` | Date and time the inventory was exported by IT or HR |
| `account_type`    |  Type of employee account **Normal** (normal account can be disabled by normal deadline), **Privileged** (account for specific ,required to be disabled within specific time)  |
| `access_type`     | **Logical** (IT system granted) or **Physical** (door, specific room) |


**<h2>Databases Design</h2>**

Supposed to be Auditing Firm Who audit the clients (Enagement refers to client)

This project has 7 tables 
spefi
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
| `ManagerID`      | VARCHAR(20)  | NOT NULL, FK → Auditors         | Engagement manager, the only auditor who can edit the policy   |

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
<br>

8. EngagementPolicies - Policy about account disprivisioning of company

| Column                | Type        | Constraints                         | Description                                                    |
|-----------------------|-------------|-------------------------------------|----------------------------------------------------------------|
| `EngagementID`        | VARCHAR(20) | PK, FK → Engagements                | Engagement Identification                                     |
| `HrRecordDeadline`    | TIME        | NOT NULL                            | HR must record the who (were) terminated by this time on the last working day |
| `TicketOpenHours`     | SMALLINT    | NOT NULL, 1–8                       | Hours after the HR record to open the IT ticket                |
| `PrivilegedDeadline`  | TIME        | NOT NULL, ≤ `NormalDeadline`        | Privileged accounts must be disabled by this time                      |
| `NormalDeadline`      | TIME        | NOT NULL                            | Normal accounts and physical access must be disabled by this time      |
| `StaffBadgeRequired`  | BOOLEAN     | NOT NULL, default FALSE             | Check if company requirs staff badge to access the gate of the office   |
| `FingerprintRequired` | BOOLEAN     | NOT NULL, default FALSE             | Check if fingerprint is required to access the gate of the office        |
| `FaceScanRequired`    | BOOLEAN     | NOT NULL, default FALSE             | Check if company required a Face Scan access the gate of the office            |
| `UpdatedBy`           | VARCHAR(20) | NOT NULL, FK → Auditors             | Manager who last saved the policy      |
| `UpdatedAt`           | TIMESTAMPTZ | NOT NULL, default CURRENT_TIMESTAMP | When the policy was last saved    |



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
    %% * new
    Auditors ||--o{ Engagements : "manages"
    Engagements ||--o| EngagementPolicies : "has policy"
    Auditors ||--o{ EngagementPolicies : "last updated by"

    Auditors {
        varchar AuditorID PK
        varchar AuditorName
        boolean isActive
    }

    Engagements {
        varchar EngagementID PK
        varchar EngagementName
        boolean isActive
        varchar ManagerID FK "Manager for engagement who edits the policy"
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

   
    EngagementPolicies {
        varchar EngagementID PK, FK "one policy per engagement"
        time HrRecordDeadline
        smallint TicketOpenHours
        time PrivilegedDeadline "not later than NormalDeadline"
        time NormalDeadline
        boolean StaffBadgeRequired "default FALSE"
        boolean FingerprintRequired "default FALSE"
        boolean FaceScanRequired "default FALSE"
        varchar UpdatedBy FK
        timestamptz UpdatedAt
    }

```

**<h2>Application Flow</h2>**

```mermaid
flowchart TD
    S([Start]):::start --> D1{is Active Auditor}:::q
    D1 -- No --> NA[Cannot Access The App]:::no --> E1([End]):::stop
    D1 -- Yes --> A[Access The App]:::yes
    A --> D0{"Are There Data in<br/>Dashboard"}:::q
    D0 -- Yes --> V[View Audit Result]:::view
    D0 -- No --> NE["This Engagement Has Not<br/>Been Audited"]:::yes
    V --> D2{Are you Audit Manager}:::q
    NE --> D2
    D2 -- No --> NM["Cannot Set Engagement's Policy<br/>Can View Policy Only"]:::no
    D2 -- Yes --> P["Can Set Policy which Follow<br/>Engagement's Policy"]:::yes
    NM --> U[Upload  4 required files]:::upload
    P --> U
    U --> D3{is Assigned Engagement}:::q
    D3 -- No --> CU[Cannot Upload File]:::no
    D3 -- Yes --> D4{"is 4 Files Uploaded<br/>with Same Engagement"}:::q
    D4 -- No --> CU
    CU -. upload again .-> U
    D4 -- Yes --> D5{Has Policy Been Set}:::q
    D5 -- No --> CR[Cannot Run Audit]:::no
    CR -. switch to another engagement .-> D0
    D5 -- Yes --> R[Can Run Audit]:::yes
    R --> RES["Audit Result will be displayed on<br/>Page"]:::result
    R --> REP[Report CSV Can Be Downloaded]:::report
    RES --> E3([End]):::stop

    classDef start fill:#fff2cc,stroke:#d6b656,color:#000
    classDef q fill:#dae8fc,stroke:#6c8ebf,color:#000
    classDef no fill:#f8cecc,stroke:#b85450,color:#000
    classDef yes fill:#d5e8d4,stroke:#82b366,color:#000
    classDef view fill:#cdeb8b,stroke:#36393d,color:#000
    classDef upload fill:#e1d5e7,stroke:#9673a6,color:#000
    classDef result fill:#60a917,stroke:#2d7600,color:#fff
    classDef report fill:#76608a,stroke:#432d57,color:#fff
    classDef stop fill:#e51400,stroke:#b20000,color:#fff

```


**<h2>Context of Work and Scope</h2>**

- This project only run audit file with 4 files and not include cleaning date or file preparation phase
- File **Account Inventory** is the real disprovisioning of granted systems for the employees.



**<h2>Audit Result Status and Audit Flag Explaination</h2>**

When run audit, result will be displayed on Dashboard, Employee Audit Result, Account Deprovisioning page.


| Status | Audit Flag | Meaning | Condition | Disabled Time | Deadline | 
|----------|---|---|------| ------| ----- |
| Pass ✅ |  -  | When employee's account was disabled **by the policy deadline on** last working day for who (was) terminated at working day. | Last Working Day = Termination Day |  Last Working Day **<i>Same As</i>**  Termination Day | Last Working Day or Termination Day | 
| Pass  ✅ | 	Disabled Before Termination | When employee's account was disabled **by the policy deadline on** last working day but before the real termination day <i>**(e.g. This staff took annual leaves until the termination day but required to return company's asset (laptop, mobile phone) at the last working day. )**</i> | Last Working Day Before Termination Day | Last Working Day **<i>Before</i>** Deadline | Last Working Day |
| Review ⚠️ |  Disabled Before Last Working Day  | When employee's account was disabled **<i>Before</i>** last working day | **Disabled** Day **<i>Before</i>** **Last Working Day** |  **<i>Before</i>** Last Working Day | Last Working Day |
|Fail ❌ | - | When employee's account was disabled **<i>After</i>** **the policy deadline on** Termination day | Disabled Day <i>**After**</i> **Deadline** | **<i>After</i>** **Deadline**  |Termination Day |
|Fail ❌ | Disabled After Last Working Day | When employee's account was disabled **<i>After</i>** **the policy deadline on** last working day | Disabled Day <i>**After**</i> **Deadline** | **<i>After</i>** **Deadline** | Last Working Day |
| Review ⚠️ | Late Disable Approved | When employee's account was disabled after the policy deadline, but with a valid late disable approval and a password reset by the policy deadline | Valid Approval and Password has been Reset by the deadeline | **<i>After</i>** Deadline by the approved date** | Approved date ```(exception_until)``` |


**<h2>Audit Result Findings Explaination</h2>**

When evidence is not consistency findings will be added to review information.

There are 31 findings.



 <ins>Ticket ↔ HR register</ins>


3 Findings

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Ticket Linked to Wrong HR Record ID | ```hr_record_id``` of Staff Termination Register of this employee not match with ```hr_record_id``` in IT Ticket  | 
 | 2. | No Ticket for Terminated Employee |  No ticket in IT Action Tickets for employee ```employee_id```  | 
 | 3. | Employee Name from HR Differs from IT Ticket File | ```employee_name``` in IT Ticket is not the same as ```employee_name``` in Staff Termination Register for the same ```hr_record_id``` (non-case sensitive) |

 
  <ins>IAM event ↔ IT Ticket</ins>

  4 Findings
  
 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. |  IAM Event Without Ticket |  IT Ticket ```ticket_id```  not found in IAM Event | 
 | 2. |  IAM Event Refers to Missing Ticket | ```ticket_id```  found in IAM Event  ```event_id``` but not found in IT Ticket file  | 
 | 3. | IAM Event Uses Another Employee's Ticket |  ```ticket_id``` in IAM Event refers to another employee | 
 | 4. | Ticket Closed Before Disable | The ticket from  IT Ticket was closed ```completed_at``` before the last successful disable ```event_timestamp``` in IAM Event  |
 
 
  <ins>Account Inventory ↔ IAM Event</ins>

 4 Findings

   
 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. |  Inventory Disabled Before IAM Disable | Snapshot time in Account Inventory ```snapshot_at```  and ```account_status``` was disabled **<i>Before</i>** IAM Event time stamp  ```event_timestamp``` | 
 | 2. |  Inventory Disabled Without Successful IAM Disable  | Account Inventory found this ```system``` was **disabled** at snapshot time   ```snapshot_at```  but in IAM Event the ```system``` status **<i>Fail</i>** or has no row for this system account | 
 | 3. | IAM Disabled but Inventory Active  | IAM Inventory snapshot for this account status still **<i>Active</i>** but IAM Event identified this account had been disabled | 
 | 4. | Granted System Not Found In Inventory | IAM Event or the closure note shows a ```system``` for the employee, but Account Inventory has no account in that ```system``` for same employee |
 
 
 <ins>Closure note ↔ IAM event <ins>

 The closure note is written by IT then check with other files (IAM Event, Account Inventory)
 

6 Findings

 | No | Findings|Meaning | Related files | 
|---|---|---|----|
| 1. | Ticket Note Says Disabled, but No Disable in IAM Event for the System | The note was written not same as IAM Event that identified which systems were disabled **<i>(e.g. All four accounts (Email, VPN, SSO, AD) disabled but in IAM Event just 2 disableds systems are found ) </i>**  | IAM Event & IT Ticket |
| 2.  |  Ticket Note Completion Not Confirmed |The note mentions a system but does not confirm it is done (e.g. "not yet", "pending", "except")  |   IAM Event & IT Ticket | 
| 3.  |  Ticket Note Requires Verification | The note says further verification is required |  IAM Event & IT Ticket & Account Inventory | 
| 4. | Ticket Note Insufficient Detail  |The note has not inform the system(s) was/were disabled (e.g. "Done as requested.")|  IT Ticket |
| 5. | Ticket Interpretation Invalid  |The note reader returned unreadable data (JSON file) - not come from uploading | IT Ticket |
| 6. | Ticket Note Spelling Incorrect | A system name in the note is misspelled (e.g. "Githb"). It is read as the closest system the employee has** | IT Ticket & Account Inventory |


<ins>HR record and IT Ticket timing with Company Policy</ins>


 4 Findings

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | HR Notification Late | HR recorded the termianted employee  ```hr_submitted_at``` after the HR record deadline in Company Policy |
 | 2. | HR Submission Time Not Found | ```hr_submitted_at``` in Staff Termination Register is blank or not a date |
 | 3. | Ticket Opened Late | IT Ticket ```created_at``` is later than company policy is allowed |
 | 4. | Time of Opening Ticket Not Found | IT Ticket ```created_at``` is blank or not a date |


<ins>IAM Event with Late disable approval </ins> 

 3 Findings

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Late Disable Approval Not Valid | The approval to disable after the deadline does not meet the rules (approver position, approved after the deadline, approved by (self) terminated employee , or missing ```exception_until```) |
 | 2. | Late Disable Approved But Disabled On Time | Late disable was approved, but every account was disabled by its deadline |
 | 3. | Password Not Reset Before Deadline |Late disable was approved but IAM Event has no successful password reset by the policy deadline |


  <ins>Self Disprovisioning</ins> 

 1 Finding

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Self Deprovisioning | (HR record, ticket created or closed, password reset or disable) was done by the theirselves (terminated employee) |


 <ins>Account Inventory with Company Policy</ins> 

 1 Finding

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Physical Access Not Found | Physical access the company requires **(Staff Badge, Fingerprint or Face Scan)** is not in Account Inventory for the terminated employee |


 <ins>IT Ticket / IAM Event ↔ HR register</ins> 

 1 Finding

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Employee Not Found Termination Register | IT Ticket or IAM Event removed access for ```employee_id``` who is not in Staff Termination Register |


 <ins>Data Quality</ins>

Problems in a row in input file. The row is still audited and the problem becomes a finding.

 4 Findings

 | No  | Findings  | Meaning | 
 |----------|---|---|
 | 1. | Record Without ID | ID (for input) file is blank (```employee_id```, ```hr_record_id```, ```ticket_id```, ```event_id```, ```inventory_id``` or ```account_id```) |
 | 2. | Blank or Invalid Value |Value in column file is blank or not valid (e.g. ```account_type``` not Normal or Privileged, ```last_working_day``` blank) |
 | 3. | Last Working Day After Termination Date | ```last_working_day``` after ```termination_effective_at``` |
 | 4. | Duplicate Record | More than one row uses the same ID |
 

**<h2>Project Limitations</h2>**


<h3>1. Completeness</h3>

- This project cannot verify the real numbers of terminated employees in case of human error of hr (forget to register terminated emploees in Staff Termination Register initially).

<h3>2. Approver Position</h3>

- This project cannot verify someone who are authorized to approve deprovisioning after deadline is the real who work as required position.

<h3>3. Jop Position</h3>

- This project cannot verify somone who are authorized to approve deprovisioning after deadline is the real who work as this position (related with granted systems of employee)

<h3>4. Granted Systems</h3>
 
- This system cannot verify completioness in case of IAM event records is incompleted data about granted systems for the specific employees by initial.

- This project can compare 2 file when granted systems from IAM Event not match with Account Inventory, findins **Granted System Not Found In Inventory** (e.g. this employee had Github and Database in IAM Event file but Github only be found in Account Inventory.


<h3>5. File Format and Required Columns</h3>

- This project requires 4 input files with required columns but in reality every company has own file format then cannot be applied to all format files.

  

<h3>6. Date and Time Formats</h3>

- This project expects full date and time values. Date-only timestamps from companies that record actions manually may give a less accurate result.
  



