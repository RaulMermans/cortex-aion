# Architecture

Follow `AGENTS.md` and `docs/adr/`. Azure executes data; Foundry executes agents; this repo is the application.

Do not add Spark, Kafka, local LLMs, LangChain, or a second API server. Keep `app/` as FastAPI until a dedicated ADR moves it. Providers live in `app/providers/`. Unimplemented modules get empty states, not fake data.
