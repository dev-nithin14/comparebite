# CompareBite – Implementation Status

This document records the implementation visible in the current repository. It is a status summary, not a claim that every planned behavior has been validated at runtime. No tests or runtime checks were run for this documentation update.

## Implemented areas

| Area | Current implementation | Status and limits |
|---|---|---|
| Structured dataset | Data preparation code under `src/data/`; API loads processed Parquet tables into pandas. | Runtime catalog is based on the bundled Zomato-derived dataset. Processed data artifacts must be present for the app to start. |
| API and frontend | FastAPI application and routes under `src/api/`; static frontend pages under `frontend/`, with shared code under `frontend/shared/`. | Present in the repository. No runtime validation is claimed here. |
| Discovery and ranking | Recommendation code under `src/recommendations/`, with locality handling under `src/location/`. | Uses available structured data and fields; exact distance calculation is not provided. |
| Comparison and drawbacks | Evidence and comparison logic under `src/comparison/`. | Uses restaurant-specific review evidence and available metadata; conclusions are limited by dataset coverage. |
| Food leaderboard | Ranking and extraction code under `src/leaderboard/`. | Ranks dataset dish mentions, not sales or independently verified popularity. |
| Review retrieval | Retrieval and vector-store code under `src/rag/`. | ChromaDB semantic retrieval is optional. When `ENABLE_VECTOR_STORE=false`, keyword fallback uses loaded review records and avoids ChromaDB initialization. |
| LLM features | Prompts and client under `src/llm/`; assistant orchestration under `src/assistant/`. | Requires `GROQ_API_KEY`. LLM output is grounded in supplied data but may be limited by sparse or incomplete evidence. |
| Guardrails | Validation, evidence, and location privacy helpers under `src/guardrails/`. | Guardrail code exists; this document does not assert complete protection or validation beyond known test results. |

## Repository paths

- API: `src/api/main.py`, `src/api/routes.py`, `src/api/schemas.py`
- Data preparation: `src/data/`
- Review retrieval and indexing: `src/rag/`
- Comparisons and drawbacks: `src/comparison/`
- Recommendations: `src/recommendations/`
- Location handling: `src/location/`
- Leaderboard: `src/leaderboard/`
- LLM and assistant: `src/llm/`, `src/assistant/`
- Guardrails: `src/guardrails/`
- Frontend entry and pages: `frontend/index.html` and feature directories under `frontend/`
- Shared frontend code and styles: `frontend/shared/`

## Local demo configuration

For a local demo that avoids ChromaDB, set `ENABLE_VECTOR_STORE=false` in the server environment before starting Uvicorn. Review retrieval then uses keyword fallback over the loaded Parquet review data. Configure `GROQ_API_KEY` only when using LLM features such as generated comparison summaries or the AI restaurant guide. Do not place the key in frontend code or commit it.

## Remaining limitations

- The runtime catalog is Zomato-only; no Mysuru OpenStreetMap catalog integration is included in these docs or implied as runtime behavior.
- Catalog and review results depend on the available processed Parquet data and its coverage and freshness.
- Keyword fallback provides lexical matching, not semantic understanding.
- Semantic retrieval depends on ChromaDB being enabled and on an available index.
- LLM features depend on Groq availability and a configured API key.
- No test results or fresh-environment startup results are asserted here.
