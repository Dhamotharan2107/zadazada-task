# Approval Workflow Guide – G1 through G6

> **Purpose:** A quick‑read, visual guide that walks you through the whole process from “first page” to the final Klaviyo hand‑off, showing where AI, manual work, QA, and human approvals fit in.

---

## 1️⃣  Start – Guide / Knowledge Page
- **What you see:** A short introductory screen (or markdown page) that explains the six approval gates (G1‑G6) and their labels.
- **Why it matters:** Sets the context so every stakeholder knows what “G1 = Brief & facts”, “G2 = Copy”, etc., means before any work begins.

---

## 2️⃣  Choose: **Email** or **Product**
| Path | When to use | Typical next step |
|------|-------------|-------------------|
| **Email** | You are working on an email campaign (e.g., promotional, newsletter). | Go to **AI‑assist** or **Manual draft** (step 3). |
| **Product** | You are updating product content (pricing, specs, descriptions). | Go to **Product‑content** page (AI or manual). |

> **Decision point:** If the task is an email → follow the **Email workflow**; if it’s a product update → follow the **Product workflow**. Both converge at the QA step.

---

## 3️⃣  Create Draft – **AI‑assist** or **Manual**
| Option | Description | Output |
|--------|-------------|--------|
| **AI‑assist** | Click “Generate with AI”. The system creates a draft using Groq‑powered templates, populates placeholders (price, dates, segment data). | AI‑generated draft (stored in memory / `campaign_output.json`). |
| **Manual** | Open the editor and type/write the content yourself. You may import data from source pages, spreadsheets, or CSV. | Manual draft (same final format as AI draft). |

> **Both paths** produce a draft that will later be reviewed by QA and human gates.

---

## 4️⃣  QA Check Page
- **What happens:** The draft (email or product) is run through the deterministic QA engine.
- **Checks performed:**
  - Technical validation (HTML lint, link reachability, SPF/DKIM/DMARC status).
  - Heuristic warnings (e.g., “missing price”, “restricted state”).
  - Automated vs. manual flags (see `01_System_Overview.md`).
- **Result:** A **QA report** card appears with:
  - Technical verdict (Pass / Warnings / Fail).
  - Human‑approval status (G1‑G6 icons).
- **Action:** If all technical checks pass, move to the **Human approval** step. If there are failures, fix them and re‑run QA.

---

## 5️⃣  Human Approval Page (Gates G1‑G6)
- **Location:** `/approvals` (dashboard UI) or via the `POST /approvals` API.
- **Form fields**
  - **Gate** – select which gate you are recording (G1‑G6).
  - **Reviewer name** – who is approving.
  - **Decision** – `APPROVED` or `REJECTED`.
  - **Notes** – free‑form explanation (e.g., “Price verified against manufacturer data”).
  - **Role** – optional (e.g., “Marketing lead”).
- **Persistence:** Each submission appends a line to `test1_email_marketing/data/approval_log.csv`.

| Gate | Label | Typical content |
|------|-------|-----------------|
| **G1** | Brief & facts | Price, dates, manufacturer verification. |
| **G2** | Copy | Brand‑phrase check, language tone. |
| **G3** | Design | Layout, images, branding. |
| **G4** | Segment & states | Klaviyo segment definition, restricted‑state legal check. |
| **G5** | QA sign‑off | Link‑click test, inbox rendering, seed‑test, SPF/DKIM/DMARC. |
| **G6** | Final send | CAN‑SPAM physical address confirmed; all prior gates approved. |

> **Workflow rule:** Gates are recorded **sequentially** but independently. You may record G1, then G2, … up to G6. All six must have a decision (preferably `APPROVED`) before the campaign can be sent.

---

## 6️⃣  Klaviyo Moving Page (Segment Push)
- **When it appears:** After G4 (Segment & states) is approved **and** the physical CAN‑SPAM address is filled in.
- **What you do:**
  1. Verify live Klaviyo segment counts (the system can fetch real‑time member counts).
  2. Confirm that restricted‑state exclusions are correct.
  3. Press “Move to Klaviyo” – this posts the segment data to Klaviyo (via the integration endpoint) and marks the gate as completed in the CSV.
- **Outcome:** The email draft is now linked to a live Klaviyo campaign and is ready for the final send (G6).

---

## 7️⃣  Final Send (G6 approval)
- **Condition:** G6 (`Final send`) has been recorded as `APPROVED` **and** the physical mailing address is present (no placeholder).
- **Action:** In the dashboard you can now schedule or manually send the campaign through Klaviyo.
- **After send:** The approval log remains as historic evidence; no further automated actions occur.

---

## 📊  Workflow Diagram (Mermaid)

```mermaid
flowchart TD
    A[Start – Guide / Knowledge Page] --> B{Email or Product?}
    B -->|Email| C[AI‑assist draft / Manual draft]
    B -->|Product| D[Product‑content draft]
    C --> E[QA Check Page]
    D --> E
    E -->|Pass| F[Human Approval / Gates G1‑G6]
    E -->|Fail| G[Fix issues ► re‑run QA]
    G --> E
    F -->|All G1‑G6 APPROVED & address filled| H[Klaviyo Moving Page]
    F -->|Not all approved| I[Record missing gates ► stay in F]
    H -->|Segment verified| J[G6 Final Send Approval]
    J --> K[Send / Schedule via Klaviyo]
    K --> L[Campaign sent – approval log preserved]
```

### Quick‑read summary of the diagram
1. **Start** → choose **Email** or **Product**.  
2. **Create draft** (AI or manual).  
3. **Run QA** → if pass, go to **Human approval** (record G1‑G6).  
4. **After all gates** → **Klaviyo moving page** (verify segment, add CAN‑SPAM address).  
5. **G6 approval** → **Send/schedule** email.  

---

## 📄  How to Use This Guide
- **Read** the sections that apply to your task (email vs. product).  
- **Follow** the numbered steps; each step has a clear “next” arrow.  
- **Refer** to the Mermaid diagram for a visual overview.  
- **If you get stuck**, look at the related files mentioned (e.g., `approval_log.csv`, `/approvals` page, `01_System_Overview.md`).  

---

*Feel free to copy this markdown into your project wiki, or let me know if you’d like a PDF or an embedded diagram in the dashboard UI.*

## Dashboard pipeline gating (new)

The dashboard's Pipeline page (/pipeline) connects the steps end-to-end:

1. POST /pipeline/email/run runs the AI draft plus every automated check in one click.
2. The approval stage shows live G1-G6 chips and stops the flow until a person records each decision.
3. POST /pipeline/klaviyo/push refuses to run unless ALL gates G1-G6 are APPROVED for the draft, a real CAN-SPAM physical mailing address is supplied (placeholders are rejected), and a Klaviyo API key is configured. It then creates only template/draft-campaign content in Klaviyo and logs the attempt to dashboard/generated/klaviyo_push_log.json.
4. There is no send, schedule or activate endpoint anywhere in the dashboard. A named person still schedules the campaign manually inside Klaviyo.
