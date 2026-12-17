# Approval System — Current Mechanism & "Move" Functionality

## Current Approval Gate System (G1–G6)

The existing approval system uses 6 sequential gates that are recorded independently:

| Gate | Label | Current Status |
|------|-------|----------------|
| **G1** | G1 Brief & facts | PENDING |
| **G2** | G2 Copy | PENDING |
| **G3** | G3 Design | PENDING |
| **G4** | G4 Segment & states | PENDING |
| **G5** | G5 QA sign-off | PENDING |
| **G6** | G6 Final send | PENDING |

### How Recording Works

**Endpoint**: `POST /approvals`  
**Form fields**: `gate`, `reviewer_name`, `decision`, `notes`, `role`  
**Persistence**: Appended to `test1_email_marketing/data/approval_log.csv`

**Example**: Recording G1 APPROVED with reviewer "John Doe" and notes:
```json
{
  "gate": "G1 Brief & facts",
  "reviewer_name": "John Doe",
  "decision": "APPROVED",
  "notes": "Brief and facts verified",
  "role": "",
  "date": "2026-12-16T13:01:35Z"
}
```

**Gate advancement**: Each gate is recorded independently. There is no automatic "move to next gate" — each G1–G6 must be recorded separately via the `/approvals` form.

### No "uqid" Concept Currently

The current codebase does **not** use a `uqid` (unique identifier) for checks or items. Each check is identified by:
- Its position in the check groups (`check-group-X`)
- Its display name (`c.display_name`)
- Its status (`c.status`)

The QA report items (`product` or `email` cards) have an `id` field, but this is the card/item identifier, not a per-check `uqid`.

### What "Approval Move" Would Require

If you want to add an "approval move" button from the QA report page that advances a gate, this would require:

1. **New backend route** (`POST /approvals/move` or similar) that:
   - Accepts a `card_id` or `uqid` parameter
   - Determines the current gate for that item
   - Advances to the next sequential gate (G1→G2→G3→G4→G5→G6)
   - Records the advancement decision with reason/notes

2. **New frontend button** in `report.html` per card:
   ```html
   <button class="button button-quiet" data-move-to="G2" data-uqid="{{ card.id }}">
     Move to G2
   </button>
   ```

3. **CSV persistence** changes to track per-item gate progression (currently gates are global, not per-item)

4. **Default behavior**: If "default who like G1 next" means "advance from current gate to next", the logic would be:
   - Find the highest gate currently recorded as APPROVED/REJECTED
   - Move to the next gate number
   - Default decision: keep as PENDING or set as APPROVED with reason

### Current Workflow (No Move Needed)

The existing workflow is:
1. Run QA report → see all cards with their technical verdict + human approval status
2. Go to `/approvals` page → record G1 decision, then G2, G3, etc. sequentially
3. Each gate must be approved before moving to the next (enforced by the demo, not code)
4. Final export only available after all 6 gates approved

### Minimal Change Options

**Option A**: Keep current system as-is. Record gates G1–G6 sequentially via `/approvals` page. No "move" button needed.

**Option B**: Add a "next gate" button on each QA report card that auto-fills the gate field in the `/approvals` form with the next number. This would require:
- JavaScript to compute `current_gate + 1`
- Pre-filling the gate select in the approval form
- No changes to CSV structure

**Option C**: Add per-item gate tracking with `uqid`. This would be a significant refactor that:
- Adds a `uqid` field to QA cards
- Tracks each item's current gate separately
- Changes the CSV format
- Could break 109 existing tests

### Recommendation

Given the constraint "no framework migration; keep approval gates PENDING; never send/publish/activate", the safest approach is:

1. **Use the existing `/approvals` form** to record G1–G6 decisions sequentially
2. **From the QA report**, use the existing links:
   - "Update email campaign" → `/email-campaign`
   - "Update product content" → `/product-content`
3. **If a "move" button is genuinely needed**, implement Option B (JavaScript to pre-fill the next gate) rather than a full per-item gate tracking system

Would you like me to:
- Implement Option B (next-gate pre-filling with JavaScript)?
- Explain how to record gates G1–G6 via the existing `/approvals` form?
- Or clarify what specific `uqid`/`move` functionality you need?