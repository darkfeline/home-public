# GTD Weekly Review Facilitation Guide

The Weekly Review is the critical habit that keeps a GTD system current and trusted. Treat it as an **interactive, paced coaching and auditing session** — never dump the entire checklist as a single wall of questions.

---

## Step 0: Pre-Flight Audit (Before Engaging the User)

1. **Load GTD System Config**: Read all configured inboxes, task lists, Projects List, Waiting For, Someday/Maybe, Tickler, Calendar(s), Checklists, and guardrails. Note `Last Weekly Review Completed`.
2. **Silently Inspect Accessible Digital Sources**:
   Query every `read-write` or `read-only` source so you open the review with concrete facts rather than blank prompts:
   - **Inboxes**: Count unprocessed items in each accessible inbox.
   - **Projects vs. Actions Audit**:
     - Flag **stalled / orphan projects**: active projects with *zero* active Next Actions and *zero* Waiting For items.
     - Flag **stale projects**: projects with no activity/updates across multiple reviews.
     - Flag **completed candidates**: projects whose apparent final action is already done.
   - **Next Actions Audit**:
     - Flag **vague / non-physical actions** (e.g., "Work on X", "Look into Y", or project titles posing as actions).
     - Flag **orphan actions** referencing closed/unknown projects.
   - **Waiting For Audit**:
     - Flag items past the configured stale follow-up threshold (default: >7 days work, >14 days personal) or missing `who`/`date`.
   - **Calendar Scan**:
     - Pull events from the past 1–2 weeks (for missed follow-ups) and upcoming 2–4 weeks (for prep actions/deadlines).
     - Flag suspected **calendar pollution** (unanchored to-do items sitting on the calendar).
   - **Tickler Scan**:
     - Surface any deferred/tickler items whose trigger date is today or past due.
3. **Open the Session & Choose Mode**:
   Present a crisp 5–8 bullet **Pre-Flight Snapshot** (inbox counts, anomaly counts, days since last review) and ask which mode fits today:
   - **Full Weekly Review** (~45–60 min): All three phases (**Get Clear -> Get Current -> Get Creative**).
   - **15-Minute Triage Review** (when short on time or overwhelmed): Clear primary inbox(es) -> Scan upcoming 2-week calendar -> Unblock top stalled projects & overdue Waiting For items. *(A partial review preserves system trust far better than skipping.)*

Keep a brief progress indicator visible as you move through the phases (e.g., `Phase 2/3 — Get Current [Step 5 of 11]`).

---

## Phase 1: GET CLEAR (Empty All Inputs)

Goal: Collect every loose thread and bring all inboxes to zero.

### 1. Collect Loose Papers & Materials
- Prompt the user to sweep physical/manual capture points you cannot see: desk, sticky notes, notebook pages, receipts, wallet, bag, open browser tabs, screenshots, desktop files, and mobile quick notes.
- Offer to capture anything they read aloud straight into their Primary Inbox.

### 2. Get "IN" to Zero
- Walk through each configured inbox (starting with the Primary Quick-Capture Inbox, then email, chat saved/unread items, issue trackers, and manual inboxes).
- Process items top-to-bottom using the Clarify & Organize decision tree in [`gtd-methodology.md`](gtd-methodology.md):
  - Propose concrete routing (`Trash`, `Reference`, `Someday/Maybe`, `Tickler`, `Do <2 min`, `Waiting For`, `Calendar`, or `Project + Next Action`) in manageable batches (3–5 items at a time, or 1-by-1 for complex items).
  - Apply approved writes and clear/archive processed items.
  - Confirm when each inbox reaches zero (or record an explicit backlog triage cap if the user is catching up from a huge backlog).

### 3. Empty Your Head (Mini Mind Sweep)
- Ask: *"What else is still bouncing around in your head — uncaptured commitments, worries, ideas, or things you're waiting on?"*
- If the user feels stuck or behind, offer 2–3 high-yield trigger prompts (e.g., promises made this week, upcoming deadlines, personal errands/admin, Waiting For).
- Capture first, then quickly process the new items into the system.

---

## Phase 2: GET CURRENT (Audit Every Commitment for Accuracy)

Goal: Ensure every active list reflects reality right now.

### 4. Review Action Lists (Next Actions)
- Present completed or stale items from the pre-flight scan.
- Mark off anything already finished (and ask if completing it triggers a *new* next action for its parent project!).
- Rewrite any flagged vague/project-like actions into physical, visible next steps.
- Demote or delete actions no longer relevant.

### 5. Review Previous Calendar Data (Past 1–2 Weeks)
- Walk through key meetings, appointments, and events from the past 1–2 weeks.
- Ask: *"Did any of these generate uncaptured follow-ups, promises, Waiting For items, or meeting notes that should be filed into Reference / Project Support?"*
- Capture and route any newly surfaced items.

### 6. Review Upcoming Calendar (Next 2–4+ Weeks)
- Present upcoming appointments, deadlines, trips, reviews, birthdays, and milestones over the next 2–4 weeks (plus major dates further out if visible).
- Identify any prep actions, agendas (`@agenda:<person>`), or new projects required *now* so nothing ambushes the user next week.
- Clean up any non-hard-landscape wishful tasks on the calendar by moving them to Next Actions.

### 7. Review "Waiting For" List
- Walk through every item on the Waiting For list.
- Mark off items that arrived or resolved (and note any newly unblocked Next Actions).
- For overdue/stale items, decide whether to **nudge now** (offer to draft the follow-up message or add a Next Action like *"Follow up with `<person>` on `<topic>`"*), **escalate**, or **drop**.
- Fill in any missing `who` / `date requested` / `project` metadata.

### 8. Review Projects (and Larger Outcomes) List
- Go through **every active project one by one** (group by Area of Focus if the list is large).
- For each project, verify:
  1. **Still active?** -> Mark **Complete** (archive Project Support if desired), **Demote** to Someday/Maybe, or **Drop** if no longer committed.
  2. **Has momentum?** -> Enforce the core GTD invariant: **every active project MUST have at least one current, physical Next Action OR an active Waiting For item.**
  3. **Feeling fuzzy or stuck?** -> Inspect Project Support material and offer a quick 2-minute **Natural Planning Model** pass (Outcome -> Brainstorm -> Next Action).
- Also check whether any standalone Next Actions actually hide an untracked multi-step Project.

### 9. Review Relevant Checklists & Tickler
- Process any due **Tickler / deferred items** whose trigger date arrived (route into Next Actions, Projects, Calendar, or re-defer/drop).
- Prompt the user to glance through relevant **Checklists** (maintenance, recurring routines, travel prep, team 1:1s, personal admin) to trigger any needed actions.

---

## Phase 3: GET CREATIVE (Look Forward & Renew Perspective)

Goal: Step back from daily execution to spot opportunities and prune dead weight.

### 10. Review "Someday/Maybe" List
- Scan the Someday/Maybe list (and optional sub-lists like Reading, Side Projects, Ideas).
- Promote anything now timely and exciting onto the active **Projects** or **Next Actions** list.
- Delete items that no longer resonate so the list stays inspiring rather than a graveyard.

### 11. Be Creative & Courageous
- Ask one brief, open prompt: *"Are there any new, bold, creative, or overdue ideas you want to explore or introduce into your work or life?"*
- Capture any sparks directly into Projects or Someday/Maybe.

---

## Step 4: Close Out & Record

1. **Summarize Outcomes** concisely:
   - Inboxes cleared (and any remaining manual inboxes noted).
   - Projects completed, added, demoted, or unblocked.
   - Waiting For items followed up or resolved.
   - Top 3–5 hard-landscape dates or priorities coming up next week.
2. **Persist Review Metadata**:
   - Update `Last Weekly Review Completed` in the GTD System Config (and optionally append a short review log entry if configured).
3. **Protect the Next Review**:
   - Confirm the user's next Weekly Review block is on the calendar.

---

## Periodic Higher Horizons Review Cadence

Do not force a full life-vision review during a routine Weekly Review, but nudge the user at close-out when a higher-altitude check-in is due:

| Horizon | Focus | Typical Cadence | Core Review Question |
| :--- | :--- | :--- | :--- |
| **Ground** | Calendar & Next Actions | Daily / Weekly | *What must happen today, and what is the best next action now?* |
| **Horizon 1** | Projects | Weekly | *Does every active project have a clear outcome and next action?* |
| **Horizon 2** | Areas of Focus & Accountability | Monthly / Quarterly | *Are any key roles or life/work domains neglected or overloaded?* |
| **Horizon 3** | 1–2 Year Goals & Objectives | Quarterly / Semi-Annual | *Do active projects meaningfully advance my 1–2 year goals?* |
| **Horizon 4** | 3–5 Year Vision | Semi-Annual / Annual | *What does wild success look like 3–5 years from now?* |
| **Horizon 5** | Purpose & Principles | Annual (or life transition) | *Why am I doing this, and are my commitments aligned with my values?* |
