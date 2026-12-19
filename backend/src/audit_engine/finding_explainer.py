from pathlib import Path

import pandas as pd


EXPLANATION_RULES = {

    "Ticket Linked to Wrong HR Record ID": {
        "audit_explanation": (
            "The IT deprovisioning ticket references an HR record that "
            "does not match the employee in the Staff Termination Register."
        ),
        "potential_impact": (
            "The deprovisioning request may be associated with the wrong "
            "employee termination record."
        ),
        "recommended_follow_up": (
            "Verify the employee ID and HR record ID against the "
            "Staff Termination Register and correct the ticket reference."
        )
    },

    "Employee Name from HR Differs from IT Ticket File": {
        "audit_explanation": (
            "The IT ticket points to the employee's HR record, but the "
            "employee name on the ticket is not the name in that HR record."
        ),
        "potential_impact": (
            "The ticket may have been raised for a different person, or one "
            "of the files has a wrong name, so the ticket may not be evidence "
            "for this leaver."
        ),
        "recommended_follow_up": (
            "Ask the client which name is correct and confirm the ticket was "
            "raised for this leaver."
        )
    },

    "IAM Event Refers to Missing Ticket": {
        "audit_explanation": (
            "An IAM Event references a ticket that cannot be found "
            "in the available IT ticket records."
        ),
        "potential_impact": (
            "The IAM activity cannot be linked to an available "
            "IT deprovisioning request."
        ),
        "recommended_follow_up": (
            "Obtain the referenced IT ticket or investigate "
            "why the ticket record is unavailable."
        )
    },

    "IAM Event Without Ticket": {
        "audit_explanation": (
            "An IAM Event for the employee has no ticket reference, although "
            "the employee has an IT deprovisioning ticket."
        ),
        "potential_impact": (
            "The access change cannot be traced to an approved request, so "
            "it is not clear who requested it or whether it followed the "
            "deprovisioning process."
        ),
        "recommended_follow_up": (
            "Ask the IT team which ticket the IAM Event belongs to and obtain "
            "evidence that the change was requested and approved."
        )
    },

    "IAM Event Uses Another Employee's Ticket": {
        "audit_explanation": (
            "The IAM Event and its referenced IT ticket identify "
            "different employees."
        ),
        "potential_impact": (
            "The IAM activity may not belong to the employee "
            "identified in the IT ticket."
        ),
        "recommended_follow_up": (
            "Verify the employee identifiers in the IAM Event "
            "and IT ticket with the responsible IT team."
        )
    },

    "Ticket Closed Before Disable": {
        "audit_explanation": (
            "The IT ticket was closed before the last successful IAM disable "
            "under that ticket."
        ),
        "potential_impact": (
            "The ticket says the work was done while an account could still "
            "be used, so the ticket is not reliable evidence of when access "
            "was removed."
        ),
        "recommended_follow_up": (
            "Ask IT who closed the ticket and why it was closed before the "
            "disable was done."
        )
    },

    "Inventory Disabled Before IAM Disable": {
        "audit_explanation": (
            "The inventory snapshot shows the account as Disabled, but IAM "
            "only disabled it after the snapshot time. When the snapshot is "
            "before the last working day, this finding is also raised if IAM "
            "has no successful disable at all."
        ),
        "potential_impact": (
            "The inventory or the IAM log may have the wrong time, so the "
            "real disable time cannot be confirmed. A disable before the last "
            "working day was done while the employee was still working."
        ),
        "recommended_follow_up": (
            "Check the snapshot time and the IAM Event time with the "
            "system owner and confirm when the account was really disabled."
        )
    },

    "Inventory Disabled Without Successful IAM Disable": {
        "audit_explanation": (
            "The inventory snapshot shows the account as Disabled, but IAM "
            "has no successful disable for it: there is no event, or the "
            "disable failed."
        ),
        "potential_impact": (
            "There is no audit trail showing who disabled the account, when, "
            "or through which process."
        ),
        "recommended_follow_up": (
            "Obtain additional deprovisioning evidence and verify "
            "the account status with the system owner."
        )
    },

    "IAM Disabled but Inventory Active": {
        "audit_explanation": (
            "IAM disabled the account before the inventory snapshot, "
            "but the snapshot still shows the account as Active."
        ),
        "potential_impact": (
            "The account inventory may not accurately represent "
            "the account's access status at the snapshot time."
        ),
        "recommended_follow_up": (
            "Review the IAM Event and inventory snapshot with "
            "the system owner to establish the correct account status."
        )
    },

    "No Ticket for Terminated Employee": {
        "audit_explanation": (
            "No IT deprovisioning ticket was found for "
            "the employee."
        ),
        "potential_impact": (
            "There may be insufficient documentation to demonstrate "
            "that the access removal request was recorded and processed."
        ),
        "recommended_follow_up": (
            "Request the relevant IT service ticket or alternative "
            "evidence of the deprovisioning activity."
        )
    },

    "Ticket Interpretation Invalid": {
        "audit_explanation": (
            "The interpreted completed systems information "
            "for the IT ticket is missing or invalid."
        ),
        "potential_impact": (
            "The systems identified as completed in the ticket "
            "cannot be reliably reconciled against IAM evidence."
        ),
        "recommended_follow_up": (
            "Review the original ticket closure note and correct "
            "or verify the completed systems information."
        )
    },

    "Ticket Note Says Disabled, but No Disable in IAM Event for the System": {
        "audit_explanation": (
            "The ticket states that a system was deprovisioned, "
            "but no matching successful IAM disable event was found."
        ),
        "potential_impact": (
            "The ticket statement may not be sufficiently "
            "supported by the available IAM activity records."
        ),
        "recommended_follow_up": (
            "Investigate the missing IAM Event and obtain "
            "independent evidence of the system account status."
        )
    },

    "Ticket Note Completion Not Confirmed": {
        "audit_explanation": (
            "The ticket mentions one or more systems but does not "
            "explicitly confirm deprovisioning or identify a required "
            "verification step for those systems."
        ),
        "potential_impact": (
            "The access-removal status of the mentioned systems cannot "
            "be concluded from the ticket closure note."
        ),
        "recommended_follow_up": (
            "Confirm the status of each mentioned system and obtain "
            "matching IAM evidence before concluding the audit."
        )
    },

    "Ticket Note Insufficient Detail": {
        "audit_explanation": (
            "The ticket closure note does not identify a specific system "
            "whose deprovisioning can be matched to IAM evidence."
        ),
        "potential_impact": (
            "The ticket statement alone is insufficient to demonstrate "
            "which individual system accounts were deprovisioned."
        ),
        "recommended_follow_up": (
            "Obtain system-level completion details and reconcile each "
            "system against its corresponding IAM disable event."
        )
    },

    "Ticket Note Requires Verification": {
        "audit_explanation": (
            "The ticket closure note indicates that additional "
            "verification is required."
        ),
        "potential_impact": (
            "The deprovisioning status of the identified system "
            "may remain unconfirmed."
        ),
        "recommended_follow_up": (
            "Verify the outstanding system status and obtain "
            "supporting evidence before concluding the review."
        )
    },

    "HR Notification Late": {
        "audit_explanation": (
            "HR recorded the leaver in the Staff Termination Register "
            "after the HR record deadline in the company policy."
        ),
        "potential_impact": (
            "IT may learn about the leaver too late to remove access by "
            "the deadline."
        ),
        "recommended_follow_up": (
            "Ask HR why the record was late and confirm the leaver "
            "process was followed."
        )
    },

    "Ticket Opened Late": {
        "audit_explanation": (
            "The IT deprovisioning ticket was opened later than the hours "
            "allowed after the HR record."
        ),
        "potential_impact": (
            "Access removal may start late, so accounts may stay active "
            "after the employee leaves."
        ),
        "recommended_follow_up": (
            "Ask the service desk why the ticket was opened late and "
            "check the access removal times."
        )
    },

    "HR Submission Time Not Found": {
        "audit_explanation": (
            "The Staff Termination Register has no time when HR recorded "
            "the leaver."
        ),
        "potential_impact": (
            "The audit cannot check whether HR recorded the leaver on "
            "time, or whether the ticket was opened on time."
        ),
        "recommended_follow_up": (
            "Obtain the HR record time from HR and check it against the "
            "company policy."
        )
    },

    "Time of Opening Ticket Not Found": {
        "audit_explanation": (
            "The IT ticket has no time when it was opened."
        ),
        "potential_impact": (
            "The audit cannot check whether the ticket was opened on time "
            "after the HR record."
        ),
        "recommended_follow_up": (
            "Obtain the ticket creation time from the service desk "
            "system."
        )
    },

    "Late Disable Approval Not Valid": {
        "audit_explanation": (
            "The approval to disable access after the deadline does not "
            "meet the approval rules: approver position, approval time, "
            "approver independence or complete details."
        ),
        "potential_impact": (
            "Accounts may have stayed active after the deadline without "
            "proper approval."
        ),
        "recommended_follow_up": (
            "Obtain a valid approval from a Manager, Director or "
            "Executive given before the deadline, or treat the late "
            "disable as an exception."
        )
    },

    "Late Disable Approved But Disabled On Time": {
        "audit_explanation": (
            "A late disable was approved for the employee, but every "
            "account was disabled by its deadline."
        ),
        "potential_impact": (
            "The approval was not needed. This may show that approvals "
            "are given without checking the need."
        ),
        "recommended_follow_up": (
            "Ask why the late disable was approved and confirm the "
            "approval process."
        )
    },

    "Self Deprovisioning": {
        "audit_explanation": (
            "A step of the leaver process (HR record, ticket, password "
            "reset or disable) was done by the leaver."
        ),
        "potential_impact": (
            "Without segregation of duties, the leaver could keep access "
            "or record steps that were not done."
        ),
        "recommended_follow_up": (
            "Confirm with another person that the leaver's access was "
            "fully removed, and review who may perform these steps."
        )
    },

    "Ticket Note Spelling Incorrect": {
        "audit_explanation": (
            "A system name in the ticket closure note is misspelled. It "
            "was read as the closest system the employee has."
        ),
        "potential_impact": (
            "The note may refer to a different system than the one read."
        ),
        "recommended_follow_up": (
            "Ask IT to confirm which system the note refers to."
        )
    },

    "Employee Not Found Termination Register": {
        "audit_explanation": (
            "An IT ticket or IAM Event removed access for an employee who "
            "is not in the Staff Termination Register."
        ),
        "potential_impact": (
            "The register may be incomplete, or access may have been "
            "removed for an employee who has not left."
        ),
        "recommended_follow_up": (
            "Ask HR whether the employee left. If yes, obtain the missing "
            "HR record; if not, ask IT why access was removed."
        )
    },

    "Physical Access Not Found": {
        "audit_explanation": (
            "A physical access that the company policy requires for every "
            "employee (Staff Badge, Fingerprint or Face Scan) is not in "
            "the Account Inventory for the leaver."
        ),
        "potential_impact": (
            "The audit cannot confirm that the leaver's physical access "
            "was removed."
        ),
        "recommended_follow_up": (
            "Obtain the physical access record from Facilities or "
            "Security and confirm it was removed by the deadline."
        )
    },

    "Granted System Not Found In Inventory": {
        "audit_explanation": (
            "IAM Events or an IT ticket closure note show a system for the "
            "leaver, but the Account Inventory has no account in that "
            "system for the leaver."
        ),
        "potential_impact": (
            "The account was not audited, because the audit tests the "
            "accounts in the Account Inventory. The inventory may be "
            "incomplete, and the access may still be active."
        ),
        "recommended_follow_up": (
            "Ask the client whether the leaver has an account in that "
            "system, obtain a complete inventory, and confirm the account "
            "was removed by the deadline."
        )
    },

    "Email System Not Found In Inventory": {
        "audit_explanation": (
            "Every leaver is expected to have an Email account, but the "
            "Account Inventory has no Email account for the leaver, and "
            "IAM Events and the ticket notes do not show one either."
        ),
        "potential_impact": (
            "The Email account was not audited. The inventory may be "
            "incomplete, and the mailbox may still be active."
        ),
        "recommended_follow_up": (
            "Ask the client whether the leaver had an Email account. If yes, "
            "obtain it in a complete inventory and confirm it was removed by "
            "the deadline."
        )
    },

    "Password Not Reset Before Deadline": {
        "audit_explanation": (
            "A logical account of the leaver has a valid late disable "
            "approval, but IAM has no successful password reset for the "
            "account by the policy deadline, so the deadline is not moved."
        ),
        "potential_impact": (
            "Between the deadline and the disable, the leaver could still "
            "sign in with the old password."
        ),
        "recommended_follow_up": (
            "Ask IT why the account was disabled late and why the password "
            "was not reset, and review the account's sign-in log between the "
            "deadline and the disable."
        )
    },

    "Record Without ID": {
        "audit_explanation": (
            "A row in the client's file has a blank ID (employee_id, record "
            "ID or account_id)."
        ),
        "potential_impact": (
            "The row is still audited, but it may not link to the other "
            "files. A row without employee_id cannot be tested at all."
        ),
        "recommended_follow_up": (
            "Ask the client for the missing ID and re-run the audit with the "
            "corrected file."
        )
    },

    "Blank or Invalid Value": {
        "audit_explanation": (
            "A value the audit needs is blank or not valid: account_type, "
            "access_type or last_working_day."
        ),
        "potential_impact": (
            "The deadline of the account or leaver is not certain, so the "
            "result may need review."
        ),
        "recommended_follow_up": (
            "Ask the client for the correct value and confirm the result."
        )
    },

    "Invalid Date or Time": {
        "audit_explanation": (
            "A date or time in the client file is in a form the system cannot "
            "read for certain, so it is not used: not a date, a date with no "
            "time where a time is needed, or day and month that could be read "
            "either way."
        ),
        "potential_impact": (
            "A deadline or event time that needs this value is not known, so "
            "the result is Review instead of a guessed Pass or Fail."
        ),
        "recommended_follow_up": (
            "Ask the client for the correct date and time and re-run the audit."
        )
    },

    "Last Working Day After Termination Date": {
        "audit_explanation": (
            "In the Staff Termination Register, the leaver's last working day "
            "is later than the termination date."
        ),
        "potential_impact": (
            "One of the two dates is wrong, so the deadline used for the "
            "leaver's accounts may be wrong."
        ),
        "recommended_follow_up": (
            "Ask HR which date is correct and confirm the result with the "
            "correct last working day."
        )
    },

    "Duplicate Record": {
        "audit_explanation": (
            "More than one row in the client's file uses the same ID."
        ),
        "potential_impact": (
            "Records may be counted twice or mixed up; the file may not be "
            "a reliable extract."
        ),
        "recommended_follow_up": (
            "Ask the client which row is correct and how the file was extracted."
        )
    }
}


def explain_finding(finding):

    issue = finding["issue"]

    explanation = EXPLANATION_RULES.get(issue)

    if explanation is None:

        explanation = {
            "audit_explanation": (
                "An evidence reconciliation issue was identified."
            ),
            "potential_impact": (
                "The inconsistency may affect the completeness "
                "or reliability of the audit evidence."
            ),
            "recommended_follow_up": (
                "Investigate the issue and obtain supporting evidence."
            )
        }

    return explanation.copy()


def generate_finding_explanations(findings, output_path=None):

    if not isinstance(findings, pd.DataFrame):
        raise TypeError(
            "findings must be a pandas DataFrame."
        )

    required_columns = {
        "employee_id",
        "issue"
    }

    missing_columns = required_columns - set(findings.columns)

    if missing_columns:
        raise ValueError(
            f"Finding data is missing required columns: "
            f"{sorted(missing_columns)}"
        )

 
    save_csv = output_path is not False

    if output_path is None:
        project_root = Path(__file__).resolve().parent.parent
        output_path = project_root / "finding_explanation_report.csv"
    elif output_path is not False:
        output_path = Path(output_path)

    if save_csv:
        output_path.parent.mkdir(parents=True, exist_ok=True)

    if findings.empty:
        report = findings.copy()
        for column in (
            "audit_explanation",
            "potential_impact",
            "recommended_follow_up"
        ):
            report[column] = pd.Series(dtype="object")

        if save_csv:
            report.to_csv(
                output_path,
                index=False,
                encoding="utf-8-sig"
            )
        return report

    explained_findings = []

    for _, finding in findings.iterrows():

        record = finding.to_dict()

        explanation = explain_finding(record)

        record.update(explanation)

        explained_findings.append(record)

    report = pd.DataFrame(explained_findings)

    if save_csv:
        report.to_csv(
            output_path,
            index=False,
            encoding="utf-8-sig"
        )

    return report