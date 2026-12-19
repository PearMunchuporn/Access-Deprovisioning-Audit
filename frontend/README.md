# ITGC Fronted

React + TypeScript + Vite frontend scaffold for the existing FastAPI ITGC Audit backend.

## Run locally

```bash
npm install
npm run dev
```

Create `.env` from `.env.example` 

## Pages

1. Upload - Upload required 4 files (csv, xlxs, xls) to run audit.

2. Dashboard - Display Result from auditing employee account deprovisioning across.in-scope systems **"Pass"** **"Fail"** **"Review"**

3. Employee Audit - Result of account deprovision for all systems of employees.

4. Account deprovisioning - Result of the audit on account deprovisioning within deadline or review with conditions.

5. Evidence & Findings - Display findings when inconsistency of edvidences were found.

6. Reports - Generated reports based on the audit results (4 files)

7. Audit History - History of audit runs that displayed only auditor accessing page

8. Engagement Result - List of engagements with audit results that display engagement belongs to auditor

9. Company Policy - Audit Manager can set deprovisioning policy for each engagement