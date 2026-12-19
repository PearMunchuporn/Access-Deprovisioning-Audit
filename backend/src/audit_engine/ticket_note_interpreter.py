import copy
import difflib
import hashlib
import json
import logging
import os
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from src.audit_engine.LLMservice import (
    MODEL_NAME,
    generate_response,
    llm_summary_enabled,
    unload_model,
)


logger = logging.getLogger(__name__)


# The 4 systems the AI is asked about (the AI only reads these).
ALLOWED_SYSTEMS = [
    "Email",
    "SSO",
    "Active Directory",
    "VPN"
]

# Other names IT staff use for the same system in closure notes.
# Each entry: (regex, case-sensitive?). "AD" is case-sensitive so that
# the word "ad" is not read as Active Directory. "Azure AD" is handled
# first (see find_mentions), so it is never read as Active Directory.
SYSTEM_ALIASES = {
    "Email": [
        (r"\bE-?mail\b", False),
        (r"\bmailbox(?:es)?\b", False),
        (r"\bOutlook\b", False),
        (r"\bExchange\b", False),
        (r"\bGmail\b", False),
    ],
    "SSO": [
        (r"\bSSO\b", False),
        (r"\bsingle[\s-]sign[\s-]on\b", False),
        (r"\bOkta\b", False),
    ],
    "Active Directory": [
        (r"\bActive Directory\b", False),
        (r"\bAD\b", True),
    ],
    "VPN": [
        (r"\bVPN\b", False),
        (r"\bGlobalProtect\b", False),
        (r"\bAnyConnect\b", False),
    ],
    # Short names, used only when the employee has that system.
    "GitHub": [(r"\bGH\b", True)],
    "GitLab": [(r"\bGL\b", True)],
    "Salesforce": [(r"\bSF\b", True), (r"\bSFDC\b", True)],
    "Azure": [(r"\bAzure\s+AD\b", False), (r"\bEntra(?:\s+ID)?\b", False)],
    "Google Cloud": [(r"\bGCP\b", True)],
    "SAP SuccessFactors": [(r"\bSuccessFactors\b", False)],
    "Microsoft Dynamics": [(r"\bDynamics(?:\s+365)?\b", False)],
}

# A general word that names a kind of system. It counts only when the
# employee has exactly one system of that kind; otherwise it is unclear.
GENERIC_TERMS = [
    (r"\bgit\b(?:\s+(?:account|access|repo(?:sitory|sitories|s)?))?",
     ["GitHub", "GitLab", "Bitbucket"]),
    (r"\bcloud\b(?:\s+(?:account|console|access))?",
     ["AWS", "Azure", "Google Cloud"]),
    (r"\bdatabase\b|\bDB\b",
     ["PostgreSQL", "MySQL", "SQL Server", "Oracle Database"]),
    (r"\bERP\b",
     ["Oracle ERP", "SAP", "Microsoft Dynamics"]),
    (r"\bCRM\b", ["Salesforce", "HubSpot"]),
    (r"\bHR\s+system\b|\bHRIS\b|\bHRMS\b",
     ["Workday", "SAP SuccessFactors", "Oracle HCM"]),
]

# Words that look like system names but are common English words.
SPELLING_STOPWORDS = {
    "access", "account", "accounts", "disabled", "removed", "revoked",
    "completed", "deactivated", "pending", "server", "servers", "system",
    "systems", "email", "emails", "ticket", "closed", "verified",
}


def _system_patterns(system):
    """Regexes for one system: its own name (any case) plus its short names."""
    words = [re.escape(word) for word in system.split()]
    patterns = [(r"\b" + r"\s+".join(words) + r"\b", False)]
    for alias in SYSTEM_ALIASES.get(system, []):
        if alias not in patterns:
            patterns.append(alias)
    return patterns


def find_mentions(text, systems=None):
    """Replace every system the note names with a marker §n§.

    systems: the employee's logical systems (default: the 4 original ones).
    Longer names are matched first, so "SAP SuccessFactors" is never read
    as "SAP" and "Oracle Database" never as "Oracle ERP".

    Returns (marked text, systems in order, spelling fixes, unclear words).
    """
    systems = list(systems or ALLOWED_SYSTEMS)
    marked = str(text)
    found = []
    spelling = []
    unclear = []

    def marker(system):
        if system not in found:
            found.append(system)
        return f" §{found.index(system)}§ "

    # "Azure AD" is the cloud identity service of Azure, not Active Directory.
    marked = re.sub(
        r"\bAzure\s+AD\b",
        lambda m: marker("Azure") if "Azure" in systems else " §x§ ",
        marked,
        flags=re.IGNORECASE,
    )

    pairs = []
    for system in systems:
        for pattern, case_sensitive in _system_patterns(system):
            pairs.append((system, pattern, case_sensitive))
    # Longest name first.
    pairs.sort(key=lambda item: len(item[0]), reverse=True)

    for system, pattern, case_sensitive in pairs:
        marked = re.sub(
            pattern,
            lambda m, system=system: marker(system),
            marked,
            flags=0 if case_sensitive else re.IGNORECASE,
        )

    for pattern, kind in GENERIC_TERMS:
        own = [system for system in systems if system in kind]
        if not re.search(pattern, marked, re.IGNORECASE):
            continue
        if len(own) == 1:
            marked = re.sub(pattern, lambda m: marker(own[0]), marked, flags=re.IGNORECASE)
        else:
            # Two or more systems of that kind: the note does not say which.
            if len(own) > 1:
                for match in re.finditer(pattern, marked, re.IGNORECASE):
                    term = match.group(0).strip()
                    if [term, own] not in unclear:
                        unclear.append([term, own])
            marked = re.sub(pattern, " §x§ ", marked, flags=re.IGNORECASE)

    # Misspelled names ("Githb"), checked only against this employee's systems.
    candidates = {}
    for system in systems:
        key = system.replace(" ", "").lower()
        if len(key) >= 4:
            candidates[key] = system

    def fix_spelling(match):
        word = match.group(0)
        key = word.replace(" ", "").lower()
        if key in SPELLING_STOPWORDS or key in candidates:
            return word
        close = difflib.get_close_matches(key, list(candidates), n=2, cutoff=0.85)
        if len(close) != 1:
            return word
        system = candidates[close[0]]
        spelling.append((word.strip(), system))
        return marker(system)

    # Two-word names first ("Active Directry"), then single words.
    marked = re.sub(r"\b[A-Za-z]{2,}\s+[A-Za-z]{4,}\b",
                    lambda m: fix_spelling(m) if any(
                        " " in system for system in systems) else m.group(0),
                    marked)
    marked = re.sub(r"\b[A-Za-z]{4,}\b", fix_spelling, marked)

    return marked, found, spelling, unclear


def mentions_system(system, text):
    """True when the text names the system or one of its short names."""
    _, found, _, _ = find_mentions(text, [system])
    return system in found


def named_systems(text, systems):
    """Systems the text names by full name or short name.

    Generic words ("database") and spelling guesses are not counted.
    Longest name first, so "SAP SuccessFactors" is never read as "SAP".
    """
    systems = list(dict.fromkeys(systems))
    found = []

    def marker(system):
        if system not in found:
            found.append(system)
        return " § "

    marked = re.sub(
        r"\bAzure\s+AD\b",
        lambda m: marker("Azure") if "Azure" in systems else " § ",
        str(text),
        flags=re.IGNORECASE,
    )
    pairs = [
        (system, pattern, case_sensitive)
        for system in systems
        for pattern, case_sensitive in _system_patterns(system)
    ]
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    for system, pattern, case_sensitive in pairs:
        marked = re.sub(
            pattern,
            lambda m, system=system: marker(system),
            marked,
            flags=0 if case_sensitive else re.IGNORECASE,
        )
    return found


def extract_json(response):

    try:
        json_start = response.find("{")

        if json_start == -1:
            raise ValueError("No JSON object found.")

        result, _ = json.JSONDecoder().raw_decode(
            response[json_start:]
        )

        if not isinstance(result, dict):
            raise ValueError("LLM response must be a JSON object.")

        return result

    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError(
            f"Cannot parse LLM JSON response: {error}\n"
            f"Raw response:\n{response}"
        )


def get_source_systems(closure_note, systems=None):
    """Systems the note names, from the employee's systems."""
    return find_mentions(closure_note, systems)[1]


# A sentence that says the work was done ...
COMPLETION_PATTERN = (
    r"\b(?:disabled|deactivated|deactivation|deprovisioned|removed|revoked"
    r"|shut\s*down|shutdown|completed|succeeded|successful(?:ly)?)\b"
)

# ... unless the same sentence says it was not done, failed or is still open.
NEGATION_PATTERN = (
    r"\bnot\b|n't\b|\bnever\b|\bcannot\b|\bcould\s+not\b"
    r"|\bincomplete\b|\bpending\b|\bin\s+progress\b|\bawaiting\b"
    r"|\bwaiting\b|\bunresolved\b|\bscheduled\b|\bunable\s+to\b"
    r"|\bfail(?:ed|ure|s)?\b|\berror\b"
    r"|\bremain(?:s|ed)?\s+(?:enabled|active|open)\b"
    r"|\bstill\s+(?:enabled|active|open)\b"
)

# "all accounts", "all four accounts", "all in-scope systems" ...
# It means all of the employee's logical accounts.
ALL_SYSTEMS_PATTERN = (
    r"\ball\s+(?:(?:four|4|\d+|in-scope|required|logical|user|his|her|their)\s+)*"
    r"(?:accounts|systems|access(?:\s+points)?|applications|apps)\b"
    r"|\ball\s+(?:four|4|in-scope|required)\b"
)

EXCEPTION_PATTERN = r"\b(?:except|excluding|other\s+than|apart\s+from)\b"

VERIFICATION_PATTERN = (
    r"\brequires?\s+(?:(?:additional|further)\s+)?verification\b"
    r"|\bneeds?\s+(?:(?:additional|further)\s+)?verification\b"
    r"|\bpending\s+(?:additional\s+)?verification\b"
    r"|\bverification\s+required\b"
    r"|\bmust\s+be\s+verified\b"
    r"|\bneeds?\s+to\s+be\s+verified\b"
    r"|\bawaiting\s+(?:additional\s+|further\s+)?verification\b"
)


def _split_sentences(closure_note):
    return re.split(r"[.!?;\n]+", closure_note)


def _marked_systems(sentence, found):
    """Systems marked §n§ in one sentence of a marked note."""
    return [found[int(n)] for n in re.findall(r"§(\d+)§", sentence)]


def refers_to_all_systems(closure_note):
    """True when the note says "all accounts" (every logical account)."""
    return bool(re.search(ALL_SYSTEMS_PATTERN, closure_note, re.IGNORECASE))


def read_note(closure_note, systems=None):
    """The rule-based reading of one note for one employee's systems."""
    systems = list(systems or ALLOWED_SYSTEMS)
    marked, found, spelling, unclear = find_mentions(closure_note, systems)
    sentences = _split_sentences(marked)

    completed = []
    all_mentioned = False

    for sentence in sentences:
        if not re.search(COMPLETION_PATTERN, sentence, re.IGNORECASE):
            continue
        if re.search(NEGATION_PATTERN, sentence, re.IGNORECASE):
            continue

        if re.search(ALL_SYSTEMS_PATTERN, sentence, re.IGNORECASE):
            all_mentioned = True
            # "all accounts except AD": the systems after "except" are left out.
            exception = re.search(EXCEPTION_PATTERN, sentence, re.IGNORECASE)
            excluded = (
                _marked_systems(sentence[exception.end():], found) if exception else []
            )
            sentence_systems = [s for s in systems if s not in excluded]
        else:
            sentence_systems = _marked_systems(sentence, found)

        for system in sentence_systems:
            if system not in completed:
                completed.append(system)

    # A system that another sentence says is not done / failed / pending
    # is not completed, even if "all accounts" was claimed.
    for sentence in sentences:
        if re.search(NEGATION_PATTERN, sentence, re.IGNORECASE):
            for system in _marked_systems(sentence, found):
                if system in completed:
                    completed.remove(system)

    verification = []
    for sentence in sentences:
        if re.search(VERIFICATION_PATTERN, sentence, re.IGNORECASE):
            for system in _marked_systems(sentence, found):
                if system not in verification:
                    verification.append(system)

    if all_mentioned or refers_to_all_systems(marked):
        mentioned = list(systems)
    else:
        mentioned = list(found)

    return {
        "mentioned_systems": mentioned,
        "completed_systems": completed,
        "verification_systems": verification,
        "requires_verification": bool(
            re.search(VERIFICATION_PATTERN, marked, re.IGNORECASE)
        ),
        "insufficient_detail": not bool(mentioned),
        "spelling_fixes": [list(item) for item in spelling],
        "unclear_terms": unclear,
        "source_systems": found,
    }


def get_completed_systems(closure_note, systems=None):
    return read_note(closure_note, systems)["completed_systems"]


def has_verification_requirement(closure_note):
    return bool(re.search(VERIFICATION_PATTERN, closure_note, re.IGNORECASE))


def get_verification_systems(closure_note, systems=None):
    return read_note(closure_note, systems)["verification_systems"]


def is_problem_note(reading):
    """A note that will raise a finding: only these are sent to the AI."""
    return bool(
        reading["insufficient_detail"]
        or reading["requires_verification"]
        or reading["spelling_fixes"]
        or reading["unclear_terms"]
        or set(reading["mentioned_systems"]) - set(reading["completed_systems"])
    )


def validate_summary(
    summary,
    source_systems,
    verification_systems
):

    if not isinstance(summary, str) or not summary.strip():
        return False

    # Summary must mention every identified system
    for system in source_systems:

        if not mentions_system(system, summary):
            return False

    # Summary must preserve verification details
    if verification_systems:

        has_verification = re.search(
            r"\bverification\b|\bverified\b",
            summary,
            re.IGNORECASE
        )

        if not has_verification:
            return False

        for system in verification_systems:

            if not mentions_system(system, summary):
                return False

    return True


def summary_rejection_reason(summary, source_systems, verification_systems):
    """Plain-English reason why validate_summary rejected the AI summary."""
    if not isinstance(summary, str) or not summary.strip():
        return "the AI returned no summary"

    missing = [
        system for system in source_systems
        if not mentions_system(system, summary)
    ]
    if missing:
        return f"it did not mention {', '.join(missing)}"

    if verification_systems and not re.search(
        r"\bverification\b|\bverified\b", summary, re.IGNORECASE
    ):
        return "it left out that verification is required"

    return "it did not pass the summary checks"


# Change this when the prompt changes, so old cached AI answers are not used.
PROMPT_VERSION = "2"


class AIStopped(Exception):
    """The AI timed out once in this run, so it is not called again."""


def interpret_closure_note(closure_note, systems=None, ai=None):
    """Read one closure note for one employee.

    systems: the employee's logical systems (default: the 4 original ones).
    ai: the AI caller of this run (AiRunner), or None for the default.
    The rules decide the result. The AI only reads the 4 original systems,
    and only for notes that raise a finding.
    """
    reading = read_note(closure_note, systems)
    # The AI is asked only about the 4 original systems (Email, SSO, AD, VPN).
    source_systems = [s for s in reading["source_systems"] if s in ALLOWED_SYSTEMS]
    verification_systems = [
        s for s in reading["verification_systems"] if s in ALLOWED_SYSTEMS
    ]
    if ai is None:
        ai = AiRunner()

    prompt = f"""
Analyze the following IT deprovisioning ticket closure note.

Extract only information explicitly stated in the note.
Do not assume that unspecified systems were completed.
Do not invent information.

Return valid JSON only, using this structure:

{{
    "mentioned_systems": [],
    "completed_systems": [],
    "requires_verification": false,
    "insufficient_detail": false,
    "summary": ""
}}

Rules:
- Recognize Email, SSO, Active Directory, and VPN.
- Short names count too: AD = Active Directory, mailbox/Outlook =
  Email, single sign-on/Okta = SSO, GlobalProtect/AnyConnect = VPN.
  Azure AD is not Active Directory.
- In the JSON lists, always use the full names: Email, SSO,
  Active Directory, VPN.
- Include every system mentioned in the note.
- A system is completed when its sentence uses words such as
  disabled, deactivated, deprovisioned, removed, revoked,
  shut down, completed, or successful.
- A system is NOT completed when the same sentence also says
  not, pending, in progress, awaiting, scheduled, failed,
  still active, or still enabled.
- When one verb covers several systems ("X and Y disabled"),
  every system before the verb is completed.
- Example: "SSO and VPN removed. AD pending." gives
  completed_systems ["SSO", "VPN"].
- Set requires_verification to true when verification
  is explicitly required.
- Set insufficient_detail to true when no specific
  system is identified.
- A generic statement such as "Account deprovisioning
  completed" does not confirm individual systems.
- Generate a concise summary using the source evidence.
- Include every mentioned system and its status.

Closure note:
{closure_note}
"""

    # The AI's own reading, kept before the rules overwrite it below,
    # so the page can show where the AI and the rules agree.
    ai_completed_systems = None

    if source_systems and is_problem_note(reading) and ai.can_run():
        try:
            result = ai.ask(prompt, closure_note)

            ai_value = result.get("completed_systems")
            if isinstance(ai_value, list):
                # Accept short names from the AI too ("AD" -> Active Directory).
                ai_completed_systems = [
                    system for system in ALLOWED_SYSTEMS
                    if any(mentions_system(system, str(value)) for value in ai_value)
                ]
        except AIStopped:
            result = {"summary": closure_note.strip()}
        except Exception as error:
            # Audit decisions are derived from source text below, not from
            # model availability. Keep the audit running with a source fallback.
            # Log only the first line: the full error can contain the
            # model's raw reply, which repeats the client's closure note.
            logger.warning(
                "LLM interpretation unavailable: %s",
                str(error).splitlines()[0] if str(error) else type(error).__name__,
            )
            result = {
                "mentioned_systems": [],
                "completed_systems": [],
                "requires_verification": False,
                "insufficient_detail": False,
                "summary": closure_note.strip()
            }
    else:
        # Generic notes cannot support system-level conclusions; do not
        # spend LLM time creating a summary that cannot add audit evidence.
        result = {
            "mentioned_systems": [],
            "completed_systems": [],
            "requires_verification": False,
            "insufficient_detail": True,
            "summary": closure_note.strip()
        }

    # Preserve the original source note as the audit evidence. The LLM
    # may provide an optional summary, but it must never replace evidence
    # or determine the completion status used by reconciliation.
    ai_summary = result.get("summary")
    ai_summary_valid = bool(source_systems) and validate_summary(
        ai_summary,
        source_systems,
        verification_systems
    )

    # Kept so the page can show what the AI wrote, and why it was rejected.
    ai_summary_text = (
        ai_summary.strip()
        if ai_completed_systems is not None and isinstance(ai_summary, str)
        else None
    )
    ai_summary_reason = (
        None if ai_summary_valid
        else summary_rejection_reason(ai_summary, source_systems, verification_systems)
    )
    if ai_summary_valid:
        result["ai_summary"] = ai_summary
    else:
        result["ai_summary"] = closure_note.strip()

    # The audit result always comes from the rules, never from the AI.
    for key in (
        "mentioned_systems", "completed_systems", "verification_systems",
        "requires_verification", "insufficient_detail", "spelling_fixes",
        "unclear_terms",
    ):
        result[key] = reading[key]

    result["summary"] = closure_note.strip()

    # None when the AI did not run or did not return a valid list.
    result["ai_completed_systems"] = ai_completed_systems
    result["ai_used"] = ai_completed_systems is not None
    # True only when the AI ran and its summary passed validate_summary.
    result["ai_summary_valid"] = result["ai_used"] and ai_summary_valid
    result["ai_summary_text"] = ai_summary_text
    result["ai_summary_reason"] = ai_summary_reason
    return result


def ai_rule_check(interpretation):
    """Per system: rule-based reading vs AI reading of the closure note.

    The rule-based reading is the one the audit uses. The AI reading is
    shown only to compare; a disagreement never changes a result.
    """
    def as_list(value):
        return list(value) if isinstance(value, (list, tuple, set)) else None

    completed = as_list(interpretation.get("completed_systems")) or []
    verification = as_list(interpretation.get("verification_systems")) or []
    ai_completed = as_list(interpretation.get("ai_completed_systems"))

    rows = []
    for system in as_list(interpretation.get("mentioned_systems")) or []:
        if system in completed:
            rule = "Completed"
        elif system in verification:
            rule = "Needs verification"
        else:
            rule = "Not confirmed"

        if ai_completed is None:
            ai = None
            agree = None
        else:
            ai = "Completed" if system in ai_completed else "Not completed"
            agree = (system in completed) == (system in ai_completed)

        rows.append({"system": system, "rule": rule, "ai": ai, "agree": agree})

    return rows


def ticket_notes_for_display(ticket_interpretation):
    """Closure note, AI summary and rule check of each ticket, for the page."""
    import pandas as pd

    notes = {}
    for _, ticket in ticket_interpretation.iterrows():
        record = {
            key: None if not isinstance(value, (list, tuple, set, dict)) and pd.isna(value) else value
            for key, value in ticket.to_dict().items()
        }
        closure_note = record.get("closure_note")
        ai_used = bool(record.get("ai_used"))
        ai_summary_valid = bool(record.get("ai_summary_valid"))

        notes[str(record["ticket_id"])] = {
            "closure_note": None if pd.isna(closure_note) else str(closure_note),
            # Shown only when the AI ran and its summary passed the checks.
            "ai_summary": record.get("ai_summary") if ai_summary_valid else None,
            "ai_used": ai_used,
            # The AI ran, but its summary failed the checks (for example it
            # left out a system), so it is not shown.
            "ai_summary_rejected": ai_used and not ai_summary_valid,
            # What the AI wrote and why it was rejected (only when rejected).
            "ai_summary_rejected_text": (
                record.get("ai_summary_text") if ai_used and not ai_summary_valid else None
            ),
            "ai_summary_rejected_reason": (
                record.get("ai_summary_reason") if ai_used and not ai_summary_valid else None
            ),
            "rule_check": ai_rule_check(record),
        }

    return notes


class AiRunner:
    """Calls the AI for one audit run.

    - Answers are kept in a cache file (AI_NOTE_CACHE_FILE, default
      backend/ai_note_cache.json), so a note already read is not sent again.
      The cache is keyed by model, prompt version and note.
    - After the first timeout or connection error, the AI is not called again
      in this run (the rules still read every note).
    """

    def __init__(self):
        self.enabled = llm_summary_enabled()
        self.stopped = False
        self.calls = 0
        path = os.getenv("AI_NOTE_CACHE_FILE", str(BACKEND_DIR / "ai_note_cache.json"))
        self.cache_path = Path(path) if path.strip() else None
        self.cache = {}
        self.changed = False
        if self.enabled and self.cache_path and self.cache_path.exists():
            try:
                self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.cache = {}

    def can_run(self):
        return self.enabled

    def _key(self, prompt):
        text = f"{MODEL_NAME}|{PROMPT_VERSION}|{prompt}"
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def ask(self, prompt, closure_note):
        key = self._key(prompt)
        if key in self.cache:
            return copy.deepcopy(self.cache[key])
        if self.stopped:
            raise AIStopped()
        try:
            self.calls += 1
            response = generate_response(prompt)
        except Exception as error:
            # Timeout or Ollama not running: stop calling for this run.
            self.stopped = True
            logger.warning(
                "AI stopped for this run: %s",
                str(error).splitlines()[0] if str(error) else type(error).__name__,
            )
            raise
        result = extract_json(response)
        self.cache[key] = result
        self.changed = True
        return copy.deepcopy(result)

    def save(self):
        if not (self.changed and self.cache_path):
            return
        try:
            self.cache_path.write_text(
                json.dumps(self.cache, ensure_ascii=False), encoding="utf-8"
            )
        except OSError as error:
            logger.warning("AI cache not saved: %s", error)


def interpret_tickets(tickets, inventory=None):
    """Interpret closure notes from the currently uploaded ticket dataset.

    inventory: the Account Inventory. Each note is read against the logical
    systems of the ticket's employee. Without it, the 4 original systems.
    """
    import pandas as pd

    if not isinstance(tickets, pd.DataFrame):
        raise TypeError("tickets must be a pandas DataFrame.")

    required_columns = {"ticket_id", "employee_id", "closure_note"}
    missing_columns = required_columns - set(tickets.columns)
    if missing_columns:
        raise ValueError(
            f"Ticket data is missing required columns: {sorted(missing_columns)}"
        )

    systems_by_employee = {}
    if inventory is not None and not inventory.empty:
        logical = inventory
        if "access_type" in inventory.columns:
            logical = inventory[inventory["access_type"] != "Physical"]
        for employee_id, rows in logical.groupby("employee_id"):
            systems_by_employee[employee_id] = list(dict.fromkeys(rows["system"].dropna()))

    analyzed_tickets = []

    # Many tickets share the same note (copied templates). The result depends
    # on the note and the employee's systems, so each pair is read once.
    results_by_note = {}
    ai = AiRunner()

    try:
        for _, ticket in tickets.iterrows():
            record = ticket.to_dict()
            closure_note = record.get("closure_note")

            if pd.isna(closure_note) or not str(closure_note).strip():
                interpretation = {
                    "mentioned_systems": [],
                    "completed_systems": [],
                    "verification_systems": [],
                    "requires_verification": False,
                    "insufficient_detail": True,
                    "spelling_fixes": [],
                    "unclear_terms": [],
                    "summary": "No closure note available."
                }
            else:
                note_text = str(closure_note)
                systems = systems_by_employee.get(record["employee_id"]) or ALLOWED_SYSTEMS
                key = (note_text, tuple(systems))
                if key not in results_by_note:
                    results_by_note[key] = interpret_closure_note(note_text, systems, ai)
                # Copy, so one ticket's record never changes another's.
                interpretation = copy.deepcopy(results_by_note[key])

            record.update(interpretation)
            analyzed_tickets.append(record)
    finally:
        ai.save()
        # Release the model from memory as soon as the run has finished.
        if ai.calls:
            unload_model()

    return pd.DataFrame(analyzed_tickets)


if __name__ == "__main__":

    note = (
        "Email, SSO and Active Directory deprovisioning completed. "
        "VPN status requires verification."
    )

    result = interpret_closure_note(note)

    print("\nTicket Closure Note Interpretation Result:")
    print(json.dumps(result, indent=4))