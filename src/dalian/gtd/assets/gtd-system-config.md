# GTD System Configuration

> Portable system map for agent-assisted Getting Things Done (GTD).
> Store this in the agent's persistent memory (if supported) or in a dedicated file
> in the user's GTD workspace / knowledge store, and keep only durable configuration
> here — never duplicate live task lists or calendar entries that belong in the
> authoritative tools below.

- **Last Updated**: YYYY-MM-DD
- **Scope**: `[Work | Personal | Unified (Work + Personal)]`
- **Persistence Mode**: `[Agent Memory (<path/key>) | Workspace File (<path>) | Knowledge Store Note (<path/URL>)]`

## 1. Capture & Inboxes

- **Primary Quick-Capture Inbox** (default target for new captures):
  - Tool / Path / Destination: `<e.g., ~/notes/inbox.md or Todoist Inbox>`
  - Access: `[read-write | read-only | manual]`
  - Entry Format: `<e.g., - [ ] YYYY-MM-DD HH:MM <raw item> (source)>`
- **All Inboxes to Clear During Processing / Weekly Review**:
  | Inbox | Tool / Location | Agent Access | Notes |
  | :--- | :--- | :--- | :--- |
  | Primary Capture | `<path or app>` | `read-write` | Default target for quick captures |
  | Email | `<account(s)>` | `<access>` | `<e.g., work + personal>` |
  | Chat / Messages | `<app(s)>` | `<access>` | `<e.g., DMs, saved/starred messages>` |
  | Issue / Bug Trackers | `<tracker(s)>` | `<access>` | `<optional>` |
  | Physical In-Tray | `<desk / notebook / wallet>` | `manual` | User gathers during Get Clear |
  | Other (Tabs, Voice, etc.) | `<source(s)>` | `<access>` | `<optional>` |

## 2. Tasks & Action Lists

- **Task System**: `<tool / format / file path>` (`[read-write | read-only | manual]`)
- **Next Actions Location / Query**: `<list, file, tag, or filter>`
- **Contexts** (keep lean — real tools, locations, people, or energy states):
  - `<e.g., @computer, @calls, @errands, @home, @office, @deep-work, @low-energy, @agenda:<person/meeting>>`
- **Waiting For Location / Format**:
  - Location: `<list, file, or tag>`
  - Convention: `<e.g., <item> — waiting on <person/org> (requested YYYY-MM-DD) [Project: <name>]>`
  - Stale Follow-Up Threshold: `<e.g., 7 days (work) / 14 days (personal)>`
- **Someday / Maybe (Incubation)**:
  - Location: `<list, file, or tag>`
  - Optional Sub-Lists: `<e.g., Books/Reading, Side Projects, Travel, Purchases>`
- **Tickler / Deferred Items**:
  - Mechanism: `<e.g., task start/defer dates, dated calendar reminders, or tickler folder>`

## 3. Projects & Higher Horizons

- **Master Projects List**: `<list, folder, file, or tag>` (`[read-write | read-only | manual]`)
- **Project Support Material**: `<folder, vault directory, drive, or workspace convention>`
- **Project-to-Action Linking Convention**: `<e.g., tag #proj/<slug>, wikilink, or native project container>`
- **Horizon 2 — Areas of Focus & Accountability**:
  - `<e.g., Engineering Execution, Team/Mentoring, Health, Finances, Home, Relationships>`
- **Higher Horizons (Optional — Horizons 3–5)**:
  - Location of 1–2yr Goals / 3–5yr Vision / Purpose & Principles: `<path or none>`

## 4. Calendar ("Hard Landscape")

- **Authoritative Calendar(s)**: `<work calendar, personal calendar, etc.>`
- **Agent Access**: `[read-write | read-only | manual]`
- **Rules**: Strictly time-specific appointments, day-specific actions, and day-specific info/deadlines (never a wishful to-do list).
- **Default Review Window**: Past `<1–2>` weeks / Upcoming `<2–4>` weeks.

## 5. Knowledge Store (Reference & Checklists)

- **Primary Reference / Knowledge Store**: `<Obsidian vault, Notion, Drive, Markdown dir, etc.>` (`[read-write | read-only | manual]`)
- **Filing Structure / Taxonomy**: `<e.g., topic folders, PARA, flat with tags/backlinks>`
- **Checklists Location**: `<e.g., ~/notes/checklists/ — Weekly Review, Travel, Maintenance, 1:1s>`

## 6. Weekly Review & Agent Guardrails

- **Weekly Review Schedule**: `<e.g., Friday 15:00–16:00 (60 min)>`
- **Last Weekly Review Completed**: `YYYY-MM-DD` (or `not yet run`)
- **Higher Horizons Review Cadence**: `<e.g., Monthly (Horizon 2) / Quarterly (Horizons 3–5)>`
- **Allowed Autonomous Agent Actions** (no extra prompt required):
  - `<e.g., append raw items to Primary Capture Inbox; read calendars/lists/inboxes for Weekly Review prep>`
- **Actions Requiring Explicit User Confirmation**:
  - `<e.g., deleting/archiving items, modifying calendar events, sending follow-up messages, closing or dropping projects, moving/reorganizing reference files>`
- **Boundaries & Privacy Notes**:
  - `<e.g., keep personal items out of work tools; never mix confidential work details into personal stores>`
