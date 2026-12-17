"""Local CSV-backed human approval log (assessment demo only).

This is NOT a production authentication or identity system. It persists the
gate, reviewer name, optional role, UTC timestamp, decision and notes to the
existing approval_log.csv format so approvals survive application restarts.
Original PENDING rows are kept as the initial reference and new records are
appended; no gate is ever auto-approved.
"""

from __future__ import annotations

import csv
import re
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
BASE = APP_DIR.parent.parent
APPROVAL_FILE = BASE / "test1_email_marketing/data/approval_log.csv"
FIELDNAMES = ["gate", "reviewer_name", "role", "date", "decision", "notes", "draft_id"]

GATES = [
    {"id": "G1", "label": "G1 Brief & facts", "name": "Brief & facts"},
    {"id": "G2", "label": "G2 Copy", "name": "Copy"},
    {"id": "G3", "label": "G3 Design", "name": "Design"},
    {"id": "G4", "label": "G4 Segment & states", "name": "Segment & states"},
    {"id": "G5", "label": "G5 QA sign-off", "name": "QA sign-off"},
    {"id": "G6", "label": "G6 Final send", "name": "Final send"},
]
GATE_BY_ID = {g["id"]: g for g in GATES}
VALID_DECISIONS = ("APPROVED", "REJECTED")
DEMO_NOTE = (
    "Local assessment demo only: approvals are stored in a CSV file without "
    "authentication or verified reviewer identity. Do not treat as production sign-off."
)


class ApprovalError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


def normalize_gate(value: str) -> dict:
    raw = (value or "").strip() if isinstance(value, str) else ""
    if not raw:
        raise ApprovalError("invalid_gate", "Gate is required (valid gates: G1-G6).")
    match = re.match(r"^(G[1-6])(?:\b|$)", raw, re.I)
    if not match:
        match = re.match(r"^([1-6])$", raw)
        if match:
            gate_id = f"G{match.group(1)}"
        else:
            raise ApprovalError("invalid_gate", f"Unknown gate '{raw}'. Valid gates: G1, G2, G3, G4, G5, G6.")
    else:
        gate_id = match.group(1).upper()
    gate = GATE_BY_ID[gate_id]
    # If the caller passed a label after the ID, accept the canonical label only if it matches.
    rest = raw[len(match.group(0)):].strip(" -:–—") if match else ""
    if rest and raw.lower() not in (gate["id"].lower(), gate["label"].lower(), gate["name"].lower()):
        # Unknown suffix labels are rejected only when they clearly name another gate; allow free text after Gx if it contains gate name.
        if not rest.lower().startswith(gate["name"].lower()):
            raise ApprovalError(
                "invalid_gate",
                f"Gate '{raw}' does not match {gate['label']}. Use G1-G6 or the exact gate label.",
            )
    return gate


def normalize_decision(value: str) -> str:
    raw = (value or "").strip().upper() if isinstance(value, str) else ""
    if raw not in VALID_DECISIONS:
        raise ApprovalError(
            "invalid_decision",
            f"Decision must be one of {', '.join(VALID_DECISIONS)} (got {value!r}).",
        )
    return raw


def _clean_text(value, field: str, *, required: bool, max_len: int) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        value = str(value)
    cleaned = re.sub(r"[\r\n\t]+", " ", value).strip()
    if required and not cleaned:
        raise ApprovalError(f"invalid_{field}", f"{field.replace('_', ' ').title()} is required.")
    if len(cleaned) > max_len:
        raise ApprovalError(f"invalid_{field}", f"{field.replace('_', ' ').title()} must be {max_len} characters or fewer.")
    if required and len(cleaned) < 2:
        raise ApprovalError(f"invalid_{field}", f"{field.replace('_', ' ').title()} is too short.")
    return cleaned


def _ensure_header(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size == 0:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            for gate in GATES:
                writer.writerow({
                    "gate": gate["label"], "reviewer_name": "", "role": "",
                    "date": "", "decision": "PENDING", "notes": "", "draft_id": "",
                })


def load_approval_rows(path: Path | None = None) -> list[dict]:
    file_path = Path(path or APPROVAL_FILE)
    if not file_path.exists():
        return []
    try:
        with file_path.open(encoding="utf-8-sig", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    except OSError:
        return []


def gate_status(path: Path | None = None, draft_id: str = "") -> list[dict]:
    rows = load_approval_rows(path)
    scope = str(draft_id or "").strip()
    result = []
    for gate in GATES:
        latest = None
        for row in rows:
            raw_gate = str(row.get("gate") or "").strip()
            decision = str(row.get("decision") or "").strip().upper()
            if not raw_gate or not decision or decision == "PENDING":
                continue
            if str(row.get("draft_id") or "").strip() != scope:
                continue
            try:
                g = normalize_gate(raw_gate)
            except ApprovalError:
                continue
            if g["id"] == gate["id"]:
                latest = row
        status = "PENDING"
        record = None
        if latest:
            status = str(latest.get("decision") or "").strip().upper() or "PENDING"
            record = {
                "gate": gate["label"],
                "reviewer_name": latest.get("reviewer_name") or "",
                "role": latest.get("role") or "",
                "date": latest.get("date") or "",
                "decision": status,
                "notes": latest.get("notes") or "",
            }
        result.append({
            "id": gate["id"],
            "label": gate["label"],
            "name": gate["name"],
            "status": status,
            "record": record,
        })
    return result


def record_approval(gate, reviewer, decision, notes="", role="", path: Path | None = None, draft_id: str = "") -> dict:
    gate_info = normalize_gate(gate)
    decision_value = normalize_decision(decision)
    reviewer_name = _clean_text(reviewer, "reviewer", required=True, max_len=120)
    role_value = _clean_text(role, "role", required=False, max_len=80)
    notes_value = _clean_text(notes, "notes", required=False, max_len=1000)
    draft_value = _clean_text(draft_id, "draft_id", required=False, max_len=120)
    if re.search(r"[\x00-\x1f]", reviewer_name):
        raise ApprovalError("invalid_reviewer", "Reviewer name contains invalid characters.")
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    file_path = Path(path or APPROVAL_FILE)
    _ensure_header(file_path)
    record = {
        "gate": gate_info["label"],
        "reviewer_name": reviewer_name,
        "role": role_value,
        "date": timestamp,
        "decision": decision_value,
        "notes": notes_value,
        "draft_id": draft_value,
    }
    with file_path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writerow(record)
    return record


def approval_summary(path: Path | None = None, draft_id: str = "") -> dict:
    scope = str(draft_id or "").strip()
    statuses = gate_status(path, draft_id=scope)
    pending = [g["id"] for g in statuses if g["status"] == "PENDING"]
    approved = [g["id"] for g in statuses if g["status"] == "APPROVED"]
    rejected = [g["id"] for g in statuses if g["status"] == "REJECTED"]
    return {
        "draft_id": scope,
        "gates": statuses,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "all_approved": len(approved) == len(GATES),
        "human_approved": len(approved) == len(GATES),
        "note": DEMO_NOTE,
        "auto_send": False,
        "auto_publish": False,
    }
