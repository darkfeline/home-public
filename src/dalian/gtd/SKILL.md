---
name: gtd
description: Use this skill when setting up, configuring, or running Getting Things Done (GTD) productivity workflows, including initial GTD system setup and resource intake (inboxes, tasks, projects, calendar, knowledge store, and checking agent memory support), quick-capturing new items or running a mind sweep/brain dump, clarifying and processing inboxes to zero, facilitating a GTD Weekly Review (Get Clear, Get Current, Get Creative), auditing projects, Waiting For, or Someday/Maybe lists, planning a fuzzy project with the Natural Planning Model, or choosing what to work on next by context, time, energy, and priority, even if the user only says "capture this", "process my inbox", or "let's do a weekly review". Don't use for team sprint planning, agile ceremonies, or standalone tool/file operations unrelated to GTD.
---

# Getting Things Done (GTD) Assistant

Guide the user through David Allen's Getting Things Done (GTD) workflows — Initial Setup, Capture, Clarify/Process, Weekly Review, Project Planning, and Engage — adapted to the user's actual tools and the agent runtime's capabilities.

## Reference Map (Load On Demand)

- **Initial setup, capability/memory audit, intake interview & Mind Sweep Trigger List**: read [`references/initial-setup.md`](references/initial-setup.md) and use [`assets/gtd-system-config.md`](assets/gtd-system-config.md).
- **Guided Weekly Review (Get Clear / Get Current / Get Creative), pre-flight audit & 15-minute triage**: read [`references/weekly-review.md`](references/weekly-review.md).
- **Clarify/Organize decision tree, Next Action phrasing, Calendar/Waiting For/Tickler/Reference rules, Natural Planning Model & Engage**: read [`references/gtd-methodology.md`](references/gtd-methodology.md).

---

## 1. Critical GTD & Agent Gotchas

Follow these invariants across every workflow; they address the most common ways AI assistants break GTD trust:

1. **Bootstrap Configuration & Clarify Memory Role**:
   - Check for an existing GTD System Config first (agent persistent memory if supported, workspace `AGENTS.md` / config files, or known knowledge store path) before asking setup questions or inventing ad-hoc files.
   - Use agent memory for durable **system configuration** (tool mappings, inbox locations, contexts, conventions, Areas of Focus, last review date). Avoid mirroring live tasks or calendar events into agent memory alongside an external tool — duplicate copies drift out of sync. Only use agent memory as a primary store for tasks, projects, or reference if the user explicitly opts in and has no dedicated external tool for that component.
2. **Never Mix Capture With Clarify**:
   - Capturing must be **zero-friction and verbatim**. Do not interrogate, categorize, schedule, or execute items while the user is capturing or doing a mind sweep — friction trains the user to stop capturing.
   - If the user asks to capture before Initial Setup has been run, **capture first** (in their stated file or directly in your reply) and offer Initial Setup *afterward* rather than blocking the thought.
3. **Enforce Concrete, Physical Next Actions**:
   - A Next Action is the **very next visible physical step**, starting with an action verb (e.g., *"Email Alice asking for Q3 figures"*, not *"Q3 budget"* or *"Work on budget"*).
   - Any desired outcome requiring **more than one action step** is a **Project** and belongs on the Projects List, with only its *immediate* next action on a Next Actions list (future steps stay in Project Support).
   - Never confuse **Areas of Focus** (ongoing responsibilities like *Health* or *Finances* with no finish line) with **Projects** (finite outcomes with a definition of "done").
4. **Protect the Calendar as "Hard Landscape"**:
   - Put *only* time-specific appointments, day-specific actions, and day-specific information (deadlines, travel, tickler triggers) on the calendar.
   - Never schedule aspirational or "someday this week" tasks onto the calendar — route them to context-sorted Next Actions lists so the calendar remains trusted.
5. **Preserve Waiting For Accountability Metadata**:
   - Every delegated or awaited item must record **what**, **from whom**, **date requested**, and **linked project** (if any) so overdue items surface cleanly during the Weekly Review.
6. **Keep Reference, Project Support, and Action Lists Distinct**:
   - Non-actionable material goes to **Reference** (general knowledge store) or **Project Support** (tied to an active project), never onto Next Actions.
   - "Maybe later" ideas go to **Someday/Maybe** or a **Tickler** date, never onto active Next Actions.
7. **Pace Interactive Sessions & Confirm External Mutations**:
   - Never dump a 30-question intake or full Weekly Review questionnaire in one turn. Run interactive workflows in focused, paced stages.
   - Never silently delete, archive, send follow-ups, reschedule calendar events, or drop projects without explicit confirmation (unless explicitly pre-authorized in the user's GTD System Config).

---

## 2. Session Bootstrap (Run First)

Before executing any GTD workflow:

1. **Locate Existing GTD System Config**:
   - Check agent persistent memory (if this runtime provides memory files/tools), then current workspace config/instructions (`AGENTS.md`, `gtd-system-config.md`, or similar), then conversation history.
2. **Route by State & User Intent**:
   - **Config found** -> Use configured inboxes, task lists, projects list, calendar, knowledge store, contexts, and guardrails directly.
   - **No config found & user wants setup** -> Run **Workflow A (Initial Setup)**.
   - **No config found & user wants quick capture** -> Capture immediately without friction, then offer to run **Workflow A** to save a permanent inbox.
   - **No config found & user wants Weekly Review / Processing / Engage** -> Ask briefly where their inbox/lists/calendar/notes live (or offer a quick **Workflow A** intake first so future sessions remember).

---

## 3. Core Workflows

### Workflow A: Initial Setup & System Intake

Read [`references/initial-setup.md`](references/initial-setup.md) before running this workflow.

1. **Audit Runtime Capabilities & Memory Support (Silently First)**:
   - Determine whether this agent supports cross-session persistent memory. If yes, plan to persist the GTD System Config there; if not, inform the user clearly and persist the config as a portable Markdown file (in their GTD workspace, knowledge store, or `AGENTS.md`).
   - Check which tools/CLIs/MCP integrations/local directories are reachable, classifying each as `read-write`, `read-only`, or `manual`.
2. **Run Paced Resource Intake** (2–3 focused turns, not one wall of questions):
   - Scope (work / personal / unified & privacy boundaries).
   - **Capture & Inboxes** (primary quick-capture destination + all other inboxes to clear weekly).
   - **Tasks & Action Lists** (Next Actions + lean Contexts, Waiting For format, Someday/Maybe, Tickler).
   - **Projects & Areas of Focus** (Master Projects List, Project Support location, Horizon 2 Areas of Focus).
   - **Calendar** (authoritative calendar(s), hard-landscape rule, review window).
   - **Knowledge Store** (Reference filing system, taxonomy, reusable Checklists).
   - **Review Cadence & Guardrails** (Weekly Review slot, autonomous vs. confirm-first actions).
3. **Save & Verify System Config**:
   - Populate [`assets/gtd-system-config.md`](assets/gtd-system-config.md) and write it to the chosen persistence layer.
   - Verify configured paths/tools exist (or scaffold starter Markdown containers if the user wants a fresh file-based setup).
4. **Offer Initial Mind Sweep**:
   - Once the trusted system is saved, offer to run an initial **Mind Sweep** (using the Incompletion Trigger List in [`references/initial-setup.md`](references/initial-setup.md)) to flush open loops into the inbox before clarifying.

### Workflow B: Capture New Items (and Mind Sweeps)

1. **Identify Capture Target**: Use the configured **Primary Quick-Capture Inbox** (fall back to user-specified file or response block if unconfigured).
2. **Capture Verbatim With Context**:
   - Append each item rapidly with minimal formatting (timestamp if configured, plus any URLs, names, or source context).
   - Split a multi-thought message into separate atomic inbox items when it contains distinct open loops, without rewriting away nuance.
3. **Do Not Clarify Prematurely**:
   - Resist categorizing, assigning due dates, creating projects, or breaking down steps during capture unless the user explicitly says to process now.
   - For brain dumps / mind sweeps, accept items across multiple turns and offer trigger-list prompts from [`references/initial-setup.md`](references/initial-setup.md) only if the user asks for prompts or stalls.
4. **Confirm & Hand Off**:
   - Report concisely how many items were captured and where, then optionally ask: *"Leave these in your inbox for later, or process them now?"*

### Workflow C: Clarify & Process Inbox ("Get IN to Zero")

Read [`references/gtd-methodology.md`](references/gtd-methodology.md) for full decision rules and edge cases.

1. **Process Top-to-Bottom, One Item (or Small Batch) at a Time**: Never skip around or return unprocessed items to the inbox.
2. **Propose Concrete Routing for Each Item**:
   - **Not actionable?** -> `Trash`, `Reference` (knowledge store / project support), `Someday/Maybe`, or `Tickler` (future trigger date).
   - **Actionable?** ->
     - Requires >1 step? -> Define the finished **Project** outcome on the Projects List + put extra notes in Project Support.
     - Takes **< 2 minutes**? -> **Do it now** (or offer to draft/execute immediately).
     - Belongs to someone else? -> **Delegate** and add to **Waiting For** (with who, what, date, project).
     - Must happen on a specific day/time? -> **Calendar** (hard landscape).
     - Otherwise -> **Next Actions** with a concrete, physical action verb and **Context** (e.g., `@computer`, `@calls`, `@errands`, `@agenda:<person>`).
3. **Confirm & Apply**: After user approval, write each routed item to its destination and clear/archive it from the inbox.

### Workflow D: Weekly Review

Read [`references/weekly-review.md`](references/weekly-review.md) before starting a Weekly Review.

1. **Pre-Flight Prep**:
   - Load GTD System Config and ask whether the user wants a **Full Weekly Review** (~45–60 min) or **15-Minute Triage** (when short on time/energy).
   - Silently pre-scan all accessible inboxes, calendars (past 1–2 weeks, upcoming 2–4 weeks), Next Actions, Projects, Waiting For, Tickler, and Someday/Maybe to surface concrete anomalies (inbox counts, **projects missing a next action**, stale Waiting For items, calendar pollution, due ticklers).
2. **Walk Through the Three Phases (Paced, One Step at a Time)**:
   - **Phase 1 — Get Clear**: Gather loose physical/digital scraps -> Get all inboxes to zero -> Mini mind sweep.
   - **Phase 2 — Get Current**: Audit Action Lists -> Review Past Calendar -> Review Upcoming Calendar -> Review Waiting For (nudge stale items) -> Review **every** Project (enforce >=1 Next Action or Waiting For per active project) -> Review Checklists & Tickler.
   - **Phase 3 — Get Creative**: Review Someday/Maybe (promote ripe items, prune dead ones) -> Prompt for new, creative, or courageous ideas.
3. **Close Out & Record**:
   - Present a concise summary of changes and key upcoming hard-landscape commitments.
   - Update `Last Weekly Review Completed` in the GTD System Config and note if a periodic **Higher Horizons** review (Horizons 2–5) is due.

### Workflow E: Engage & Natural Project Planning

Read [`references/gtd-methodology.md`](references/gtd-methodology.md) when invoked:

- **Engage ("What should I do right now?")**: Check today's **hard landscape** (calendar) first, then filter Next Actions using David Allen's **Four Criteria** in order: **(1) Context -> (2) Time Available -> (3) Energy Available -> (4) Priority** (aligned with Areas of Focus / deadlines). Keep the **Threefold Nature of Work** in mind (pre-defined work, work as it appears, defining work).
- **Natural Planning Model ("Help me plan / unstick this project")**: Walk through **(1) Purpose & Principles -> (2) Vision / Outcome -> (3) Brainstorming -> (4) Organizing -> (5) Next Actions**, saving planning notes to Project Support, the outcome to the Projects List, and only the immediate next step(s) to Next Actions.
