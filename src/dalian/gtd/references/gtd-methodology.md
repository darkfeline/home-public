# GTD Core Methodology Reference

Use this reference when clarifying/processing inbox items, auditing list hygiene, facilitating Natural Planning for a project, or helping the user choose what to work on next.

---

## 1. The Five Steps of GTD

1. **Capture**: Collect everything that has your attention into trusted inboxes — zero friction, zero premature organizing.
2. **Clarify**: Process each inbox item top-to-bottom to decide what it means and whether it is actionable.
3. **Organize**: Place each clarified outcome/action/non-actionable item into its proper trusted container.
4. **Reflect**: Review lists at the right cadence (Daily scan, Weekly Review, periodic Higher Horizons reviews).
5. **Engage**: Choose actions with confidence in the moment using Context, Time, Energy, and Priority.

---

## 2. Clarify & Organize Decision Tree

Process one item at a time from top to bottom. Never return an unprocessed item to the inbox.

```text
Inbox Item ("Stuff")
  └─► What is it? Is it actionable?
        ├─ NO (Not Actionable)
        │    ├─ No longer needed ──────────────────► TRASH (delete/discard)
        │    ├─ Useful info, no action ────────────► REFERENCE (Knowledge Store)
        │    │                                       (or PROJECT SUPPORT if tied to an active project)
        │    └─ Maybe later (Incubate)
        │         ├─ No fixed revisit date ────────► SOMEDAY / MAYBE
        │         └─ Revisit on specific date ─────► TICKLER (defer date / future reminder)
        │
        └─ YES (Actionable)
             ├─ Outcome requires >1 step? ─────────► Add outcome to PROJECTS LIST
             │                                       (+ put plans/notes in PROJECT SUPPORT)
             └─ Identify the VERY NEXT PHYSICAL ACTION:
                  ├─ Takes < 2 minutes? ───────────► DO IT NOW
                  ├─ Someone else should do it? ───► DELEGATE -> WAITING FOR list
                  ├─ Must happen on exact day/time? ► CALENDAR (Hard Landscape)
                  └─ Do ASAP (flexible timing) ────► NEXT ACTIONS (sorted by @context)
```

### Applying the 2-Minute Rule as an Agent
- If the next action genuinely takes under 2 minutes (e.g., replying "approved", filing a quick form, sending a short message, checking a status), do it immediately during processing rather than spending 2 minutes tracking it.
- Guardrail: For external actions (sending emails/messages, modifying shared systems), draft the 2-minute action and ask for one-word confirmation unless autonomous execution is explicitly allowed.

---

## 3. Core Container & Hygiene Rules

### Next Actions (Physical, Visible, Single Step)
Every Next Action must start with a concrete action verb describing the **very next physical movement** required to move forward — without a hidden prerequisite step.

| Weak / Broken Entry | Why It Fails | Proper GTD Next Action |
| :--- | :--- | :--- |
| `Tax return` | Project outcome, not an action | `Download 2026 W-2 and 1099 PDFs into ~/taxes/2026` |
| `Call Sarah` | Hidden prerequisite if number is unknown | `Look up Sarah's phone number in contacts` (or `Call Sarah re: Q4 timeline`) |
| `Work on migration doc` | Vague verb causes procrastination | `Draft rollback section of auth-migration.md` |
| `Fix garage` | Multi-step project disguised as one task | Project: `Garage organized and shelf repaired`; Next Action: `Measure west wall for shelf brackets` |
| `Read 40-page RFC` | Better framed with context/scope or Read/Review | `@read-review: Read sections 1–3 of RFC-42 and note questions` |

### Projects List vs. Project Support vs. Areas of Focus
- **Project (Horizon 1)**: Any desired result requiring **more than one action step** that can be completed within ~1 year and has a clear **definition of "done"** (e.g., *"Q2 budget approved"*, *"Home NAS backup automated"*).
  - Keep ONLY the project title/outcome on the Projects List — do not dump all 15 future steps onto Next Actions.
  - Every active project MUST have at least one current **Next Action** or **Waiting For** item.
- **Project Support Material**: Notes, drafts, research, future-step outlines, links, and attachments belonging to an active project. Keep separate from Next Actions so action lists stay crisp and scannable, but link directly from the project entry.
- **Areas of Focus (Horizon 2)**: Ongoing roles or standards to maintain indefinitely with no finish line (e.g., *Health*, *Finances*, *Engineering Reliability*, *Parenting*). Never list an Area of Focus on the Projects List — instead, use Areas of Focus to generate concrete projects when a standard slips.

### Calendar ("Hard Landscape")
Reserve the calendar strictly for three things:
1. **Time-specific actions**: Meetings, appointments, flights, scheduled calls.
2. **Day-specific actions**: Things that *must* happen on that exact day (e.g., *"Call Alex on his birthday"*, *"Submit tax payment by deadline"*).
3. **Day-specific information**: Travel itineraries, PTO/OOO dates, deadlines, event reminders, and tickler triggers.

**Anti-pattern**: Never dump flexible "would be nice to do Tuesday" tasks onto the calendar. When unscheduled disruptions occur, fake deadlines erode trust in the calendar and create guilt. (Exception: explicit time-blocking for a *context* or *focus session*, such as "Weekly Review" or "Deep Work block", is fine as a scheduled appointment with yourself.)

### Contexts & Agendas
- **Contexts** represent the real constraint required to perform an action: a tool, location, energy state, or person (`@computer`, `@calls`, `@errands`, `@home`, `@office`, `@deep-work`, `@low-energy`).
- Keep the context list lean (typically 5–10 contexts). If a context rarely changes whether you can do an action, drop it.
- **`@agenda` lists** group topics, questions, and updates for a specific person or recurring meeting (e.g., `@agenda:manager-1on1`, `@agenda:partner`, `@agenda:team-sync`) so you batch conversations cleanly instead of interrupting repeatedly.

### Waiting For
Track every delegated task, request, approval, order, or external dependency where the next step belongs to someone else.
- Always record: **What is awaited** + **Who owns it** + **Date requested** + **Linked project** (if any).
- Example: `Security review sign-off for API v2 — waiting on @sam (requested 2026-11-18) [Project: API v2 Launch]`

### Incubation: Someday/Maybe & Tickler
- **Someday/Maybe**: Commitments you are **not** taking on right now, reviewed during the Weekly Review (future projects, books to read, skills to learn, trips, ideas). Separating these keeps active lists honest.
- **Tickler (Bring-Forward System)**: Items you cannot or should not act on until a specific future date (e.g., renewing a lease 60 days out, revisiting a proposal after Q1, event tickets). Implemented via task start/defer dates, dated calendar reminders, or a dated tickler file/folder.

### Reference & Checklists
- **Reference**: Purely informational, non-actionable material stored in a fast, searchable Knowledge Store (manuals, receipts, notes, articles, policies). Must remain strictly separated from actionable lists.
- **Checklists**: Reusable external memory for recurring routines (Weekly Review, travel packing, release/deploy steps, quarterly maintenance) or periodic inventories (Areas of Focus, key stakeholders).

---

## 4. Natural Planning Model (For Fuzzy or Complex Projects)

When a project feels overwhelming, ambiguous, or repeatedly stalled, walk the user through David Allen's five natural planning stages (keep it lightweight — spend only as much depth as the project warrants):

1. **Purpose & Principles**: *Why are we doing this? What standards, boundaries, or constraints must we respect?*
2. **Vision / Outcome**: *What does "wild success" look, feel, and function like when this is completely done?*
3. **Brainstorming**: *Dump ideas, risks, components, questions, and possibilities freely — no editing or critiquing yet.*
4. **Organizing**: *Identify key components, milestones, dependencies, sequence, and priorities from the brainstorm.*
5. **Identifying Next Actions**: *What is the very next physical action (for each moving part, if parallel tracks exist)?*

**Where outputs go**:
- Save Stages 1–4 (purpose, vision, brainstorm, plan/milestones) into **Project Support**.
- Add/update the clear outcome on the **Projects List**.
- Add ONLY the immediate next physical step(s) to **Next Actions** (or **Waiting For** if delegated).

---

## 5. Engage: Choosing What to Do in the Moment

When the user asks *"What should I work on right now?"*:

### Check Today's Hard Landscape First
Inspect remaining time-specific and day-specific calendar commitments so you know the actual available time windows.

### Apply the Four Criteria Model (In Order)
Filter the user's Next Actions list sequentially:
1. **Context**: What can actually be done with current tools, location, and people available?
2. **Time Available**: What fits cleanly before the next calendar commitment?
3. **Energy Available**: Match task cognitive/physical demand to current energy (don't suggest deep architecture design when exhausted; suggest `@low-energy` admin or errands instead).
4. **Priority**: Among the remaining candidates, what delivers the highest payoff relative to active projects, deadlines, and Horizon 2–3 goals?

Present 2–4 concrete top recommendations with brief rationale rather than dumping the entire task database.

### Respect the Threefold Nature of Work
Help the user make conscious trade-offs among the three legitimate modes of daily work:
1. **Pre-defined work**: Executing clarified Next Actions and calendar commitments from the system.
2. **Work as it appears**: Handling real-time interruptions, urgent requests, or unexpected opportunities (consciously choosing to absorb them rather than feeling guilty, and capturing anything deferred).
3. **Defining your work**: Processing inboxes and clarifying raw inputs into actions and projects.
