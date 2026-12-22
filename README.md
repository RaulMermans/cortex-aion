<div align="center">

<img src="docs/brand/cortex-aion-lockup.png" alt="Cortex Aion" width="440" />

**Cortex Aion — An Azure-native Agentic Enterprise OS for governed business intelligence and decision-making.**

[Try it locally](#try-it) · [Architecture](#architecture) · [What is verified](#what-is-verified) · [Limitations](#known-limitations) · [Documentation](#documentation)

</div>

![Command Center with synthetic hotel data: room revenue, rooms sold and occupancy against the earlier period, a daily chart with two unusual days marked, and revenue by property](evidence/sprint-12d/02-command-center.png)

<sub>Release candidate 0.9.0-rc.1. All screenshots show the running application with synthetic data for a fictional hotel group.</sub>

## The problem

A dashboard says revenue fell. It does not say whether customers left, a pipeline failed or a definition changed. Finding out means asking several teams, and the evidence behind the decision ends up in messages nobody can trace.

Cortex Aion keeps those steps in one place. A figure leads to its source, an AI agent explains the evidence, an investigation stores what was seen, and a person approves what happens next.

## One workflow, end to end

1. The **Command Center** shows room revenue up 9.1% and marks two unusually high days.
2. **Analytics Studio** opens that metric with its rule, its distribution and the properties behind the change.
3. **Aion** receives the selected point, recalculated by the server, and explains what the evidence shows and what it does not.
4. An **investigation** stores the evidence as it was at that moment. Newer data does not change it.
5. A **proposal** passes policy checks and waits. A person approves or rejects it, and the audit trail records who and why.
6. An **executive report** brings the figures, findings and decisions together, with their sources and limits.

| | |
|---|---|
| ![Analytics Studio](evidence/sprint-12d/03-analytics-studio.png) | ![Aion with the evidence it receives](evidence/sprint-12d/05-aion-context.png) |
| Analytics Studio: comparison, moving average, unusual values | Aion in the public demonstration: calculated evidence and a labelled example reply, no model running |
| ![Governed decision](evidence/sprint-12d/07-governed-decision.png) | ![Executive report](evidence/sprint-12d/08-executive-report.png) |
| A proposal with its policy checks and audit trail | An executive report built from calculated results |

## Capabilities

- **Semantic intelligence.** Metrics are defined once, on a business ontology with published revisions. Every screen, report and agent answer uses the same calculation.
- **Statistical analysis.** Comparable periods, distributions, moving averages, unusual values and correlation, with minimum sample sizes and stated limits. No forecasts and no claims about cause. See [the methods](docs/STATISTICAL_METHODS.md).
- **Azure data.** Read-only adapters for Databricks SQL, Unity Catalog, a Delta Gold table on ADLS and Data Factory runs. Only sources the operator approved can be read.
- **Agent.** A named Microsoft Foundry agent works through a fixed list of read-only tools. Its citations are checked against evidence the application holds.
- **Governance.** A closed list of actions, denied by default. The agent can suggest; it cannot approve. No action changes anything in Azure.
- **Honest data states.** Every result says whether it is live, historical, synthetic, uploaded, unavailable or blocked. Missing data never becomes a zero or a substitute.

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture/overview.dark.svg">
  <img src="docs/architecture/overview.light.svg" alt="The private instance reads Azure data sources, calls the Foundry agent and keeps its own state in PostgreSQL. A separate public demonstration holds synthetic data only and connects to none of them.">
</picture>

Azure stores and processes the data, Microsoft Foundry runs the agent, and this repository holds the meaning, the rules and the interface. The application never copies enterprise data into its own database.

**Stack:** Next.js 15, React 19, TypeScript, Tailwind CSS · FastAPI, Pydantic, SQLAlchemy, Alembic · PostgreSQL or SQLite · Azure Container Apps, Databricks, ADLS Gen2, Data Factory, Microsoft Foundry · GitHub Actions with OIDC.

### Two separate deployments

| | Private instance | Public demonstration |
|---|---|---|
| Access | One owner, signed in through Azure | Anyone, on a fixed list of pages and operations |
| Data | Approved Azure sources | Invented data only |
| Agent | Microsoft Foundry, with daily limits | None; labelled example replies |
| State | PostgreSQL | One temporary copy per visitor |

They use the same images but cannot be combined: each refuses to start with the other's settings. The public deployment is prepared, not yet published. See [the deployment guide](docs/integrations/PUBLIC_DEMO_DEPLOYMENT.md).

## Try it

You need Python 3.12 and Node 22. No Azure account is needed.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-app.txt
(cd apps/web && npm ci)
CORTEX_PUBLIC_DEMO=1 python -m uvicorn app.main:app --port 8000 &
(cd apps/web && npm run dev)
```

Open http://127.0.0.1:3000. This is the public demonstration: nothing you change is kept.

For the full application with local storage, run `./scripts/dev.sh` instead. It includes Horizon Hospitality (synthetic) and RetailSur, which shows no figures until a live source is connected. Settings and commands are in [the development guide](docs/DEVELOPMENT.md).

## What is verified

| | State |
|---|---|
| Product workflows, statistics, public demonstration, backup and restore, database outage | Tested automatically, offline, on every change |
| Deployment of both images to a private Azure instance | Automated; the owner has observed it working |
| Live RetailSur Gold read and a Foundry turn with tools | Observed once by the owner before this release; not yet repeated on it |
| Durable PostgreSQL state, Databricks metrics and Data Factory runs in Azure | Software ready, not yet observed live |
| Public demonstration on a public address | Prepared, not deployed |

The [acceptance matrix](docs/integrations/LIVE_ACCEPTANCE_MATRIX.md) lists each check and its status. Version 1.0 waits for it.

## Known limitations

- The private instance supports **one owner**. It is not a multi-user or multi-tenant product, and the same person proposes and approves.
- The internal API trusts its private network. Nothing untrusted may run beside it.
- Request limits are counted per process, so each API runs as one replica.
- Connected sources return totals, not individual records.
- Accessibility was checked with automated rules and the keyboard, in Chromium only. No screen reader was used.

The [security assessment](docs/SECURITY_RELIABILITY_ASSESSMENT.md) has the threat model and every open finding.

## Documentation

| Topic | Where |
|---|---|
| Release notes and changes | [Release candidate](docs/releases/v0.9.0-rc.1.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) |
| Architecture and decisions | [Architecture](docs/ARCHITECTURE.md) · [Enterprise integration](docs/architecture/ENTERPRISE_INTEGRATION.md) · [Decision records](docs/adr/) |
| Operation | [Private deployment](docs/integrations/AZURE_PRIVATE_CD.md) · [Persistence and recovery](docs/integrations/PERSISTENCE_RECOVERY.md) · [Foundry agent](docs/integrations/FOUNDRY_AGENT_HANDOFF.md) |
| Design | [Design system](docs/design/SYSTEM.md) · [Executive experience](docs/design/EXECUTIVE_EXPERIENCE.md) |
| Earlier academic work | [RetailSur lakehouse, document publishing and NYC 311](docs/ACADEMIC_FOUNDATIONS.md) |

Contributors and coding agents start with [AGENTS.md](AGENTS.md).

Cortex Aion began as a project for the UAX Master's in Big Data for Business.
