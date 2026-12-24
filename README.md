# AgriGuard

AgriGuard is a domain-agnostic cybersecurity risk and business-impact planning platform that helps small and mid-sized businesses understand the technologies, workflows, integrations, and vendors they depend on, prioritize setup gaps by business impact, and track fixes through completion. Its ranked, plain-language action list is designed for non-technical staff.

AgriGuard is a planning aid. It is not a scanner, a live monitoring system, or a compliance certification.

## What it solves

- **What to tackle first:** a ranked list built from the organization's own inventory and impact analysis.
- **Viable recommendations:** credible, plain-language fixes that fit how the business runs.
- **Tickets that confirm it's done:** each fix is tracked to a close, so progress is proven.

## How it works

1. **Inventory:** record the systems, software, suppliers, and vendors the business depends on, including purpose, owner, business consequence, connections, and importance. Recognized brands (including Microsoft 365, Google Workspace, AWS, Cisco, SAP, Oracle, and common logistics providers) display logos automatically using Simple Icons. A user-provided HTTPS logo URL overrides automatic recognition; unrecognized brands show generated initials. These images load from the Simple Icons CDN or the user-provided host, so the browser makes an external request.
2. **Prioritize:** deterministic rules assess known setup gaps, business importance, online access, and possible effects on sensitive information, accurate records, and service availability. Findings appear in plain-language groups: Act now, Next up, Plan a fix, Keep an eye on it, and Good to know. The underlying rules retain their framework mappings without showing framework identifiers in the user experience.
3. **Explain:** each finding opens a pop-up with a plain-language explanation, practical setup steps, implementation guides, illustrative diagrams, official documentation, and framework references. Validate steps against the exact product, license, deployment, and business process.
4. **Track:** each finding becomes a ticket with an owner, due date, to-do steps, and an activity timeline.
5. **Verify:** when updated inventory answers show a gap is fixed, the finding closes automatically. If the gap returns, it reopens.

## Generic SMB example

The full-stack seed models **Northstar Digital Services**, an illustrative 50-person SMB using Microsoft 365, a customer portal and database, payment and accounting SaaS, employee laptops, CRM, cloud backups, and managed IT. Its declared connections capture application dependencies, data integrations, backups, and vendor support. A sample customer-service disruption includes estimated losses and recovery costs in USD. Adapt the same inventory and workflow model to retail, agencies, professional services, logistics, or light manufacturing. The browser-local prototype retains its FreshFields Foods example.

## Run the existing prototype

Run a local static web server from the repository directory (for example, `python -m http.server 8000`) and open `http://localhost:8000`. There is no build step or package dependency. The app is split across `index.html` (overview), `inventory.html`, `risks.html`, and `connections.html`; `app.js` and `styles.css` provide the shared behavior and design. Serve all pages from the same origin so browser-local data is shared consistently between them. The **Sign in** link opens `login.html`, which contains sign-in and signup UI only; it does not authenticate users or save form data. Do not enter real passwords. Inventory, tickets, and review dates are stored in the browser's local storage and are not sent to a server. Use **Reset demo** to restore sample records.

### Optional: AI-personalized advice

The required **What do you use it for, and why?** answer drives an **Advice for your business** section in each finding's help pop-up. Without a server it is built locally from keywords in that answer (alerts, remote vendor access, production lines, deliveries, records, staff sign-in) and the named owner. To have Claude rewrite the approved fix steps for the specific business, run the included Node server instead of the static server:

```
npm install
ANTHROPIC_API_KEY=... npm start   # http://localhost:8000
```

`server/personalize.mjs` is an optional legacy prototype server. Its AI-personalized advice is separate from the new API; the new backend does not include an LLM or RAG service.

## Run the full-stack application

Requirements: Docker Compose, Python 3.11+, and Node.js 20+.

1. Start PostgreSQL with pgvector from the repository root:

   ```sh
   docker compose up -d db
   ```

2. In a terminal, install and start the FastAPI backend:

   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python -m app.seed
   uvicorn app.main:app --reload
   ```

   The default database URL is `postgresql+psycopg://agriguard:agriguard@localhost:5432/agriguard`. Set `DATABASE_URL` to override it. The API is at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. Tables and the `vector` extension are initialized on startup. Re-running the seed script adds only missing sample records.

3. In a second terminal, start the Next.js frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

   Open `http://localhost:3000`. Set `NEXT_PUBLIC_API_URL` if the backend is hosted somewhere other than `http://localhost:8000`. Configure backend `CORS_ORIGINS` as a comma-separated list (default: `http://localhost:3000,http://127.0.0.1:3000`) in the backend environment or `.env`.

The dashboard offers Inventory, Risk findings, Topology map, and Operations views. API endpoints include `GET /api/organizations`, `GET/POST /api/assets`, `GET/POST /api/connections`, `GET /api/findings`, and `GET /api/operations/{summary,batches,issues}`. Findings are recomputed from declared asset and connection facts when an asset or connection is created and whenever findings are requested. Plain-language priority labels are returned; framework mappings remain in the database and are not part of the finding response. Operational impact is grouped by ISO currency code; monetary totals are returned as decimal strings and estimate direct loss minus recovered value plus extra costs.

The sample Compose credentials and unauthenticated API are for local development only. Do not expose this service or enter real business data before implementing authentication, tenant authorization, production secrets, database migrations, and operational safeguards.

Run the backend schema, rule-engine, seed, and API tests from `backend/` after installing requirements:

```powershell
python -m pytest
```

## Accessibility

The prototype is designed toward Ontario AODA requirements by following WCAG 2.0 AA practices: semantic landmarks and headings, a skip link, visible keyboard focus, keyboard-operable diagrams and tabs, accessible modal names/descriptions, trapped and restored dialog focus, status announcements for changing metrics and filters, labelled form controls, and reduced-motion support. This is not a formal AODA compliance certification. Before production use, test the deployed build with NVDA or VoiceOver, keyboard-only navigation, browser zoom up to 200%, colour-contrast tooling, mobile screen readers, and representative users with disabilities.

## App workflow

The interface uses separate Overview, Inventory, Risk plan, and Connections HTML pages with standard links, rather than hiding all page content in one document.

## Security dashboard

The Overview page opens with a dashboard written for both business owners and technical staff. A **Plain language / Technical detail** switch keeps one set of data but changes the explanation: plain language shows what each risk means for the business, while technical detail adds risk scores, score bands, control mappings, CIA ratings, and the recorded security settings for each system.

- **Headline:** a large banner with the number of urgent (critical + high) risks and the most urgent one. It is solid red when any critical risk is open, black otherwise.
- **Key numbers:** systems, open risks, closed risks, and reassessments due. Hover or keyboard-focus a number for what it means and what is behind it.
- **Colour rule:** red is used only for critical risks (solid pills, red-outlined cards and rows). High is black, medium and low are white with outlines, and "done" states use a small green tick. The two overview charts use a traffic-light scale: critical red, high black, medium yellow, low green, closed grey.
- **Risks by severity:** open and closed counts for Critical (Act now), High (Next up), Medium (Plan a fix), and Low (Keep an eye on it).
- **Open risks over 6 months:** one snapshot is saved per calendar month in this browser. Hover or keyboard-focus a colour segment to see that risk level alone for that month, including the change from the month before, or open the table view.
- **Systems at a glance:** each system's worst open risk, its risk count by severity, closed count, and review status. Expand a system to see what it does, what happens if it fails, who owns it, and each related risk with its status.
- **Reassessment schedule:** each system records a **Last checked** date (set in the inventory form or with **Mark done**). Reassessment is due 6 months later; systems that are overdue, due within 30 days, or never checked are flagged.
- **Most urgent open risks, recently closed, and tools, technology and vendors** add context from the risk plan and the connections map.

## Ticketing

Each risk-plan item is a ticket (AG-1, AG-2, ...), similar to a Jira issue. Open a ticket to post an update (a note, optionally moving it to Open, In progress, or Closed), tick off its to-do steps, and set who it is assigned to and a due date. The activity timeline shows every note, status change, step, and assignment with who made it and when; automatic opens and closes from inventory answers are logged as AgriGuard. List cards show the assignee, due date, step progress, update count, and latest update. **Board** view shows Open, In progress, and Closed columns; drag a ticket between columns to change its status (the status menu inside the ticket does the same by keyboard). `risks.html?ticket=<key>` opens a ticket directly; the dashboard's urgent items link there. Updates and your name are stored in this browser only.

On the risk plan, choose a status first (for example **Open and in progress**); a severity sub-filter then narrows that list. It is hidden for closed items. Links such as `risks.html?system=<id>` show one system's (or several comma-separated systems') tickets; each item on the connections map links to its tickets this way. Vendors and other connected items link to the tickets of the systems they connect to, directly or through one connection.

Each finding has an **Open**, **In progress**, or **Closed** status that you can change on the risk plan. When updated inventory answers show that a gap is fixed, the finding closes automatically. If the gap later returns, an automatically closed finding reopens. Status, history, and review dates are browser-local like the rest of the demo; **Reset demo** restores the sample six-month history.

When adding a technology, dependencies are chosen with tick boxes. **Independent** marks a system that works on its own; **Other** records a dependency that is not in the inventory yet.

## Connections map

The connections map shows how systems, third parties, and vendors depend on each other. Network nodes and vendor links are entered manually and saved in browser-local storage. The node inventory appears before the diagram controls. View buttons filter the map by domain, and **asset graph**, **network zones**, and **full topology** choose the layout. Hover over or keyboard-focus a system to highlight its direct links. Click a map item or use its inventory card to edit it. Removing a node or vendor clears its declared links from other records. The diagram is an explanatory view of user-entered records, not a discovered network topology or proof of actual access.

## Prototype boundaries

All records are manually entered and browser-local. Risk findings come from the user's answers and the built-in rules; the prototype does not scan systems, monitor activity, or issue commands to any system. Changes recommended by a finding should be reviewed by qualified staff and tested safely before use.

For centralized production, add authenticated company accounts, a tenant-isolated backend and database, access controls, and a retention and audit policy. Normalize updates into timestamped records that retain source and confidence. Recompute the deterministic risk rules when verified facts change; ticket completion should be owner-confirmed and keep its audit history. Label metrics as measured, source-reported, user-entered, or estimated. Never treat generated text as verified evidence.

## Development path

1. **Validate the workflow with SMB users.** Test whether the inventory questions are understandable and whether owners can turn each finding into a practical task. Keep the first version read-only and avoid collecting secrets or configuration exports.
2. **Harden the rule-based MVP.** Version a reviewed control catalog; record evidence, confidence, assumptions, framework version, risk rationale, and recommendation provenance. Add user accounts, tenant isolation, encryption, backups, audit events, export, and a supported deployment model before storing business data centrally.
3. **Add workflow and evidence.** Let users attest to controls, attach non-secret evidence, and rerun assessments. Add business-context-specific threat scenarios and reviewable dependency records.
4. **Evaluate with practitioners.** Have security professionals validate every control mapping and instruction for common SMB software stacks. Measure false positives, actionability, time to triage, and whether risk ranking matches expert judgment. Add regression tests for each rule and mapping.

## Scope and framework note

The built-in rules are illustrative and intentionally product-agnostic; a technology name alone does not imply a setting is wrong. The user-provided answers drive findings. Internal framework mappings support consistent recommendations but are not shown as compliance claims. Confirm product-specific setup steps in the vendor's current documentation and assess applicability with a qualified practitioner.
