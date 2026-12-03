# GTD Initial Setup, Resource Intake & Mind Sweep Guide

Use this guide when bootstrapping a user's GTD system for the first time, migrating tools, or updating an incomplete GTD System Configuration.

---

## Step 1: Audit Agent Capabilities & Persistence (Before Questioning the User)

Perform a silent capability check first so you ask informed questions rather than generic ones.

### 1.1 Check Agent Memory & Persistence Support

Determine how durable configuration can persist across future sessions in this agent runtime:

1. **Built-in persistent memory** (for example: a memory directory/filesystem, memory read/write tools, or persistent user-profile notes):
   - Search existing memory first to verify whether a GTD System Config or tool preferences already exist.
   - Plan to store the user's **GTD System Config** (tool locations, inbox targets, contexts, review cadence, Areas of Focus, `Last Weekly Review Completed`, and guardrails) in agent memory.
   - **Single source of truth rule**: Explain clearly to the user what agent memory is suited for vs. external tools. Never mirror live tasks, projects, calendar events, or reference notes into agent memory *alongside* an external tool (two copies inevitably drift). If the user has no dedicated external tool for a component (such as a Projects List or lightweight reference notes) and explicitly asks to keep it in agent memory, confirm whether the agent's memory is easily inspectable outside chat (e.g., plain files) and designate it as the sole authoritative store for that component.
2. **No built-in persistent memory** (stateless runtime):
   - Tell the user explicitly that this agent environment does not persist memory across sessions.
   - Offer portable persistence alternatives:
     - Save the GTD System Config as a Markdown file (e.g., `gtd-system-config.md`) inside their GTD workspace or knowledge store.
     - Optionally reference that file path from a workspace instruction file (such as `AGENTS.md` or project instructions) so future sessions load it automatically.

### 1.2 Audit Connected Tools & Data Sources

Check which relevant tools, MCP servers, CLIs, or local paths are already available in the current environment across the five GTD domains:

- **Inboxes**: email, chat/messaging, issue trackers, local inbox notes.
- **Tasks & Projects**: task manager APIs/CLIs, Obsidian/Markdown vaults, Org-mode files, plain text lists.
- **Calendar**: work and personal calendars.
- **Knowledge Store / Reference**: note vaults, wikis, cloud drives, local folders.
- **Automation / Scheduling**: whether the runtime or calendar can remind the user of their Weekly Review.

Classify each source as:
- `read-write`: agent can inspect and (with appropriate guardrails) update directly.
- `read-only`: agent can audit and report findings; user executes changes.
- `manual`: agent has no access (physical in-tray, disconnected mobile apps); agent prompts the user during reviews.

Share a brief 4–6 line capability summary with the user as you begin the intake.

---

## Step 2: Paced Resource & Configuration Intake

Never dump every intake question into a single wall of text. Run the intake in **2–3 short, focused turns**, adapting to what the user already uses and skipping questions already answered.

### Batch 1: Scope, Persistence & Inboxes

Ask concisely:
1. **Scope & boundaries**: Is this GTD system for **work**, **personal**, or **unified (work + personal)**? Are there any privacy boundaries (e.g., keeping personal tasks out of work tools)?
2. **Persistence choice**: Confirm where to store the GTD System Config (detected agent memory vs. a specific workspace/knowledge-store file).
3. **Inboxes ("IN")**:
   - Where should new **quick captures** land by default (the Primary Quick-Capture Inbox)?
   - What other inboxes accumulate unprocessed stuff that must be cleared during the Weekly Review (email accounts, chat apps, bug/issue trackers, mobile quick notes, physical desk/in-tray)?

### Batch 2: Tasks, Projects & Calendar

Ask concisely:
4. **Tasks & Action Lists**:
   - Where do **Next Actions**, **Waiting For**, **Someday/Maybe**, and **Tickler / deferred items** live (tool, file paths, or tags/lists)?
   - What **Contexts** fit how they actually work? If they don't have contexts yet, propose a lean starter set of 5–7 (e.g., `@computer`, `@calls`, `@errands`, `@home`, `@office`, `@deep-work`, `@low-energy`, `@agenda:<person/meeting>`).
5. **Projects**:
   - Where is the master **Projects List** kept, and how do projects link to Next Actions and **Project Support** material?
6. **Calendar ("Hard Landscape")**:
   - Which calendar(s) are authoritative, and what review window should Weekly Reviews scan (default: past 1–2 weeks, upcoming 2–4 weeks)?

### Batch 3: Knowledge Store, Horizons & Guardrails

Ask concisely:
7. **Knowledge Store & Checklists**:
   - Where does non-actionable **Reference** material live, and what filing convention is used (topic folders, PARA, tags/search)?
   - Where should reusable **Checklists** (Weekly Review, travel, maintenance, recurring routines) live?
8. **Areas of Focus (Horizon 2)** *(optional during initial setup; can be refined later)*:
   - What 4–8 ongoing areas of responsibility should projects trace back to (e.g., Core Engineering, Team Leadership, Health, Finances, Home, Relationships)?
9. **Weekly Review & Mutation Guardrails**:
   - Preferred day/time for the **Weekly Review** (e.g., Friday afternoon or Sunday evening, 60 min)?
   - Which actions may the agent perform autonomously (e.g., appending to Primary Capture Inbox, read-only pre-scans) vs. confirm first (deleting/archiving items, sending messages, modifying calendar events, closing/dropping projects)?

---

## Step 3: Starter Layout (Only If the User Has No Tool Yet)

If the user is starting from scratch and prefers portable plain Markdown (compatible with Obsidian, VS Code, Emacs, or Git), offer to scaffold a clean minimal directory:

```text
gtd/
├── inbox.md                  # Raw captures — goal: clear to zero regularly
├── next-actions.md           # Grouped by @context
├── projects.md               # Master list of active multi-step outcomes
├── waiting-for.md            # Delegated/awaited items (who, what, date, project)
├── someday-maybe.md          # Incubated ideas & future projects
├── tickler.md                # Dated future triggers (YYYY-MM-DD: item)
├── gtd-system-config.md      # Portable GTD System Config (if not in agent memory)
├── projects/                 # Project Support folders/notes (one per active project)
├── checklists/               # Reusable process & inventory checklists
└── reference/                # Non-actionable reference files
```

Wait for user confirmation before creating files or directories.

---

## Step 4: Save & Verify the Configuration

1. Fill out [`assets/gtd-system-config.md`](../assets/gtd-system-config.md) using the user's answers and your capability audit.
2. Write the config to the agreed persistence target (agent memory or local file).
3. Verify every configured local file/directory or tool connection is reachable and read back the saved config summary so the user can correct any path, context, or guardrail.
4. Remind the user to schedule a recurring **Weekly Review** block on their calendar (or offer to create it if calendar write access is available and approved).

---

## Step 5: Initial Collection & Mind Sweep

Once the trusted system is configured, offer to run an initial **Mind Sweep** to capture every open loop into the Primary Quick-Capture Inbox.

### Rules for Facilitating a Mind Sweep

- **Capture only**: Do not clarify, organize, estimate, or execute anything during the sweep. Every thought goes straight into the inbox verbatim.
- **Physical sweep first (optional)**: Ask the user to glance around their desk, bag, sticky notes, downloads/desktop folder, and open browser tabs, dumping anything incomplete into IN.
- **Walk triggers in small clusters**: Present 1–2 categories at a time from the Incompletion Trigger List below, capture whatever comes up, and move on only when the user says they're clear on that cluster.
- **Transition cleanly**: When the Mind Sweep finishes, stop and ask whether the user wants to rest now or begin a **Clarify & Process** pass on the inbox.

### Incompletion Trigger List

#### Professional / Work Triggers
- **Projects & Outcomes**: Projects started but unfinished; projects that need to start; exploratory "look into" items; goals or OKRs lacking clear next steps.
- **Commitments & Promises**: Promises made to manager, peers, direct reports, stakeholders, clients, or partner teams.
- **Communications**: Emails, chats, messages, calls, or code/doc reviews awaiting your reply; feedback or recognition to give; difficult conversations pending.
- **Writing & Deliverables**: Design docs, specs, proposals, reports, slides, PRs/CLs, bug fixes, evaluations, or documentation to draft, edit, or ship.
- **Meetings & Events**: Upcoming meetings needing agendas or prep; past meetings with uncaptured action items; conferences, offsites, talks, or business travel.
- **Waiting For (Work)**: Approvals, reviews, answers, data, access grants, hardware orders, vendor replies, or delegated tasks owed by others.
- **Admin, Org & Systems**: Expense reports, budgets, hiring/interviews, onboarding, performance reviews, legal/compliance training, backups, tool upgrades, or cleaning up workspaces/repos.

#### Personal / Life Triggers
- **Projects & Commitments**: Personal projects started or stalled; promises made to partner, family, friends, or community groups.
- **Home & Maintenance**: Repairs, cleaning, decluttering, storage, yard/garden, appliances, utilities, car/bike maintenance, or supplies running low.
- **Finance & Legal**: Bills, banking, taxes, budgets, investments, insurance policies, subscriptions to cancel, reimbursements, wills/estate documents, or IDs/passports expiring.
- **Health & Self**: Medical, dental, vision, or vet appointments; prescriptions; exercise/sleep/nutrition routines; ergonomics.
- **Relationships & Social**: Birthdays, anniversaries, gifts, thank-you notes, events to RSVP to, trips/vacations to plan, people to catch up with.
- **Errands & Shopping**: Purchases to research or buy; items to return, repair, donate, or lend/reclaim.
- **Learning, Leisure & Digital Hygiene**: Books/articles/courses to read or take; hobbies; backups, password/security hygiene, photo organization, inbox/bookmark cleanup.
