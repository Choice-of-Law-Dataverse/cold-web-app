# CoLD Web App

Repository for the [Choice of Law Dataverse](https://cold.global) (CoLD) — an open-access knowledge base on choice of law in international contracts, developed at the University of Lucerne. Winner of the [Swiss National ORD Prize 2025](https://ord.swiss-academies.ch/news/swiss-national-ord-prize-2025-for-legal-and-environmental-sciences). Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

> **For AI coding agents**: See [AGENTS.md](AGENTS.md) for agent-specific instructions.

## Key Features

### Connected Knowledge Network

Every record in CoLD is linked to related records across the Dataverse, forming a navigable knowledge network. The diagram below shows how all 17 datasets connect to each other:

```mermaid
graph LR
    J["Jurisdictions"] --- CD["Court\nDecisions"]
    J --- DI["Domestic\nInstruments"]
    J --- DLP["Domestic\nProvisions"]
    J --- A["Answers"]
    J --- AA["Arbitral\nAwards"]
    J --- AInst["Arbitral\nInstitutions"]
    J --- L["Literature"]
    J --- S["Specialists"]

    T["Themes"] --- Q["Questions"]
    T --- CD
    T --- DI
    T --- DLP
    T --- AA
    T --- L
    T --- HA["HCCH\nAnswers"]

    Q --- A
    Q --- HA
    Q --- CD
    Q --- DI
    Q --- DLP
    Q --- ILP["International\nProvisions"]
    Q --- RLP["Regional\nProvisions"]

    A --- CD
    A --- DI
    A --- DLP
    A --- L

    HA --- RI["Regional\nInstruments"]
    HA --- RLP
    HA --- II["International\nInstruments"]
    HA --- ILP

    CD --- DLP
    CD --- AA

    DI --- DLP
    RI --- RLP
    RI --- L
    II --- ILP
    II --- L
    ILP --- L
    RLP --- L

    S --- II
    S --- RI

    AA --- AInst
    AA --- AP["Arbitral\nProvisions"]
    AInst --- AR["Arbitral\nRules"]
    AInst --- AP
    AR --- AP
```

When viewing any record — a court decision, a statute, a treaty, or a piece of literature — users see all directly connected records. Each link leads to that record's own page with its own connections. This design supports several research patterns:

- **Trace a provision's impact.** Start from a domestic provision (e.g., Swiss IPRG Art. 116) and find every court decision that interpreted it, every questionnaire answer that references it, and every piece of literature that analyzes it.
- **Compare across jurisdictions.** Browse a questionnaire question and see how different countries answered it, which instruments implement those answers, and which court decisions have tested the rules in practice.
- **Explore arbitration networks.** Start from an arbitral award and navigate to the institution that administered it, the rules that governed the proceedings, the specific provisions applied, and related court decisions.
- **Discover literature.** View a regional or international instrument and find all academic publications that discuss it, across jurisdictions and legal traditions.
- **Find experts.** Browse a jurisdiction and see which specialists cover it, what international and regional instruments are relevant, and what cases and instruments exist.

Every entity type connects to at least two others; most connect to four or more. The result is that researchers rarely hit dead ends — following any link opens a new set of connections to explore.

### Case Analyzer

The Case Analyzer feeds new court decisions into this knowledge network. A user uploads a PDF of a court decision, and the system guides them through a multi-stage workflow — from document ingestion to moderation-ready structured data.

#### How it works

**Stage 1 — Upload.** The user uploads the PDF. The system stores it, confirms the text can be read, and creates a draft entry. Nothing is interpreted yet — the file just lands safely.

**Stage 2 — AI analysis.** The system reads the decision and streams results live as each field is extracted. Rather than feeding the entire judgment into every prompt, each extractor navigates the decision and pulls only the passages it needs. The jurisdiction of the court is identified in parallel with the choice-of-law passages; the remaining fields then fan out in an order that respects what each one depends on:

```mermaid
flowchart TD
    Upload["Upload PDF\nText validation + draft creation"]
    Upload --> Jur["Jurisdiction\ndetection"]
    Upload --> CoL["Choice-of-law\nsection extraction"]

    CoL --> Themes["Theme\nclassification"]
    CoL --> Citation["Case\ncitation"]
    CoL --> Facts["Relevant\nfacts"]
    CoL --> PIL["PIL\nprovisions"]

    Jur -.-> Themes
    Jur -.-> Citation
    Jur -.-> Facts
    Jur -.-> PIL

    CoL --> Issue["Choice-of-law\nissue identification"]
    Themes --> Issue
    Jur -.-> Issue

    CoL --> Position["Court's\nposition"]
    Themes --> Position
    Issue --> Position
    Jur -.-> Position

    subgraph CommonLaw [Common law / India only]
        Obiter["Obiter dicta"]
        Dissent["Dissenting opinions"]
    end

    CoL --> Obiter
    Themes --> Obiter
    Issue --> Obiter
    CoL --> Dissent
    Themes --> Dissent
    Issue --> Dissent
    Jur -.-> CommonLaw

    Themes --> Abstract["Abstract\ngeneration"]
    Facts --> Abstract
    PIL --> Abstract
    Issue --> Abstract
    Position --> Abstract
    Obiter --> Abstract
    Dissent --> Abstract
    Jur -.-> Abstract

    Abstract --> Review["User reviews & edits all fields"]
    Citation --> Review
    Review --> Submit["Submitted for moderation"]
```

Solid arrows show one extraction feeding into the next — the choice-of-law passages anchor the rest of the analysis, the themes shape how the issue is framed, and so on. Dotted arrows show the jurisdiction's influence: it tunes the prompts so a German civil-law decision is read with civil-law conventions and an English judgment with common-law ones, and it decides whether obiter dicta and dissenting opinions are extracted at all (those only apply to common-law jurisdictions and India). The Abstract is written last because it synthesises everything that came before. Throughout the pipeline, every field is rendered in English so the dataset is comparable across jurisdictions — with two deliberate exceptions kept verbatim in the original language: the extracted choice-of-law passages (so reviewers can check the AI against the source) and the case citation (so it matches the conventions of the court that issued it).

**Stage 3 — Review and submission.** The user sees every extracted field with a confidence indicator and can edit any of them. The jurisdiction can also be corrected here; doing so prompts a confirmation and re-runs the analysis with the corrected value. Once satisfied, the user submits the draft for moderation. A human moderator reviews every submission before it enters the Dataverse — the AI pre-populates, but humans decide what gets published.

Progress is saved continuously, so if the connection drops mid-analysis the user can resume from where they left off. Past analyses appear in a personal dashboard with their status (draft, analyzing, completed, pending review, approved, or rejected).

Try it at [cold.global/court-decision/new](https://cold.global/court-decision/new).

#### How to Moderate a Case Analysis

Open the analysis in **Moderation → Case Analyzer**. Choose **Open PDF** and check the citation and judgment against the submitted file. The page first asks whether the decision is already in CoLD and searches current court decisions by citation. Case numbers match however they are punctuated. If the search is empty, try only the case number, a distinctive party name or the CoLD ID. Use **Load More** to check additional matches. Below the search results, the page suggests decisions with the same jurisdiction and judgment date that the search did not find, including those for which CoLD has only the year. It needs a full judgment date in the analysis and says so when there is none. Confirm the court, parties, and judgment date before choosing a record.

| What you find                                             | What to do                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A new decision                                            | Once you have ruled out an existing match, choose **Create a new decision**. Every field starts selected; clear any you do not accept. Obiter dicta and dissenting opinions are selected separately and saved within the Court's Position. Choose **Create New Decision**. This creates a record in NocoDB and approves the analysis.                                                                                                                                                                                                                                                                                                                            |
| An existing decision with missing or outdated information | Select the matching decision and compare each proposed value with the published value. Empty fields start selected. Clear any you cannot verify. Select an occupied field only to replace its text. Obiter dicta and dissenting opinions are compared separately from the rest of the Court's Position; the parts you do not select stay as they are. Internal notes are appended, and a jurisdiction or PDF is offered only if missing. The submitted decision date is offered as **Date of Judgment**; **Date** is offered only if empty, because it often holds the publication date. Choose **Update** for the matching CoLD ID. This approves the analysis. |
| An existing decision that needs no changes                | Choose **Reject** to close the duplicate submission and leave the published decision unchanged.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |

If the analysis or decision changes while you are reviewing it, check the refreshed status and compare the values again before updating.

If an update or a new decision is saved only in part, the analysis is approved. Check the record for the fields named in the message and add any that are missing directly in NocoDB.

If **Check the Interrupted Creation** appears, check the indicated record in NocoDB against the selected fields. If no record ID is shown, look for recent entries in Court Decisions around the time shown. When you find the new record, enter its numeric NocoDB ID if needed, confirm the check, and choose **Approve Verified Record**. An ID you enter is accepted only if that record holds text you selected. Add any missing fields, jurisdiction, or PDF directly in NocoDB. Only choose **No Record Created — Return to Review** if you have verified that the insert did not happen. If the page shows a record ID but that record is wrong, delete it in NocoDB, then choose **Record Deleted — Return to Review**. If you are unsure, leave the review open. None of these actions repeats the insert.

If **Check the Interrupted Update** appears, open the indicated NocoDB record and compare it with the saved before and proposed values. Select only the fields you verified were saved, confirm the check, and choose **Approve Verified Changes**. Add any remaining changes in NocoDB. If nothing was saved, leave all fields unchecked, confirm the check, and choose **Nothing Saved — Return to Review**. Both actions record the outcome without repeating the write.

## Quick Start

### Prerequisites

- **Node.js v24.22.1** with pnpm 12.15.0 (pinned in `frontend/.nvmrc` and `packageManager`)
- **Python 3.14** (managed by uv)
- **uv 0.13.5** (Python package manager): `brew install uv` (macOS) or see [uv docs](https://docs.astral.sh/uv/)

### Running Locally

From the repository root:

```bash
pnpm install       # root dev tooling — also installs the git commit hooks
pnpm run setup     # installs frontend (pnpm) and backend (uv) dependencies
```

#### Try CoLD with sample data

With Docker and Docker Compose installed, run these commands in separate terminals.
You can use a fresh checkout without database credentials, a dump, or any migrations.

```bash
pnpm run dev:sample:api
pnpm run dev:sample:web
```

Open [the homepage](http://localhost:3000/) and pick a pair under **Compare Jurisdictions**,
or open [Switzerland](http://localhost:3000/jurisdiction/CHE) and add Canada.
You can also browse the [jurisdictions API](http://127.0.0.1:8000/api/v1/entities/jurisdictions).

The [SQL seed](scripts/local-db/seed.sql) fills the homepage counters, case chart, leading cases,
and domestic instrument cards. Browse a collection, open a record, or compare jurisdictions.
Treat all sample content as test data, including fictional cases, legislation, and HCCH
compatibility labels. Full-text search, sign-in, submissions, and case analysis require a
full environment.

The API command starts PostgreSQL on `127.0.0.1:55432`. Its data lives in memory.
To reset the sample, stop both servers with Ctrl+C, run `pnpm run dev:sample:stop`,
then start them again. The next start loads the current seed.

#### Run with your own configuration

```bash
pnpm run dev:web   # in one terminal  — http://localhost:3000/
pnpm run dev:api   # in another       — http://localhost:8000/api/v1/docs
```

The root `package.json` only delegates; each package can still be driven directly:

```bash
cd frontend && pnpm install && pnpm run dev
cd backend && make setup && make dev
```

## Development Workflow

[CONTRIBUTING.md](CONTRIBUTING.md) covers branching, commit format, and how pull requests are merged.

### Before Committing

A `pre-commit` hook formats and lints your **staged files** automatically — Prettier and ESLint
for the frontend, ruff for the backend, Prettier for root and `.github/` files. It needs a root
`pnpm install` to be active, in every clone and every worktree. See
[CONTRIBUTING.md](CONTRIBUTING.md#commit-hooks).

Type-checking and tests are not in the hook. Run them for each package you touched before
committing:

```bash
pnpm --dir frontend run typecheck && pnpm --dir frontend run test:run
make -C backend type-check test
```

Before pushing, run `pnpm run check:ci` (or `check:ci:web` / `check:ci:api`), the read-only suite
CI enforces. `pnpm run check` runs the same checks but rewrites every file with Prettier,
`eslint --fix` and ruff; use it when you mean to reformat.

### Code Standards

- **Conventional Commits**: `type(optional scope): description` — types: `feat`, `fix`, `perf`, `revert`, `refactor`, `docs`, `style`, `test`, `build`, `ci`, `chore`. Scopes are optional; never use `frontend`/`backend` as a scope — [Release Please](https://github.com/googleapis/release-please) assigns commits to packages by file path
- **No Barrel Files**: Avoid `index.ts`/`index.js`/`__init__.py` re-exports
- **TypeScript Only**: All frontend code must be `.ts` or `.vue` (never `.js`)

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full contribution workflow and [AGENTS.md](AGENTS.md) for detailed coding conventions.

## Project Structure

- **[frontend/](frontend/)**: Nuxt 4 application — see [frontend/README.md](frontend/README.md)
- **[backend/](backend/)**: FastAPI application — see [backend/README.md](backend/README.md)
- **[CONTRIBUTING.md](CONTRIBUTING.md)**: Branching, commits, pull requests, and code standards
- **[AGENTS.md](AGENTS.md)**: Instructions for AI coding agents

## API Documentation

The public API serves 17 datasets (court decisions, instruments, literature, arbitral awards, and more) across 63+ jurisdictions. Read-only data endpoints are publicly accessible — no API key required.

- **Production**: [api.cold.global/api/v1/docs](https://api.cold.global/api/v1/docs)
- **Local**: [localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)
- **Bulk exports**: [cold.global/learn/data-sets](https://cold.global/learn/data-sets) (CSV and XLSX)

## Further Resources

- **[Technical documentation](https://cold.global/learn/technical-documentation)** — architecture, data model, public API, search behavior, and deployment
- **[Glossary](https://cold.global/learn/glossary)** — private international law terms used across the platform
- **[Methodology](https://cold.global/learn/methodology)** — how the CoLD questionnaire is structured and data is collected

## Versioning and Deployment Policy

We continuously deploy the backend and frontend independently. Each component evolves at its own pace, with versioning applied as changes are introduced.

When creating an official release, we align the version numbers of the backend and frontend to the highest version between the two, ensuring consistency.

## Language Style Guide

For website and data input:

- Language: `en-US` — English as used in the United States
- Use the [Oxford comma](https://en.wikipedia.org/wiki/Serial_comma)
- Apply "Bluebook" title case style for titles, convert titles [here](https://titlecaseconverter.com/)
- When in doubt, look to [George](https://en.wikipedia.org/wiki/Politics_and_the_English_Language#Remedy_of_Six_Rules)

Legal terminology:

- non-State law
