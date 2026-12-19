# CompareBite – System Architecture

## 1. Architectural overview

CompareBite serves a static HTML/CSS/JavaScript frontend from a FastAPI application. API routes coordinate pandas-backed data and domain services. The runtime catalog and review evidence are loaded from processed Parquet files under `data/processed`; the catalog is based on the bundled Zomato-derived dataset and does not incorporate Mysuru OpenStreetMap listings.

The application keeps structured discovery and ranking separate from review retrieval. Pandas data supports catalog lookup, locality and preference filtering, restaurant comparisons, drawbacks, and food leaderboard results. Review evidence comes from restaurant-specific records. When enabled and available, ChromaDB provides semantic retrieval; when disabled, the retriever uses keyword matching against loaded review data. Groq-backed LLM responses are optional and use the configured `GROQ_API_KEY`; evidence supplied to comparison and assistant features grounds their explanations.

## 2. Request flow

```mermaid
flowchart LR
    Browser["Static frontend: HTML / CSS / JavaScript"] --> API["FastAPI routes and schemas"]
    API --> Data["Pandas data loaded from processed Parquet"]
    API --> Services["Recommendation, comparison, drawback, leaderboard"]
    Services --> Retriever["Restaurant-specific review retriever"]
    Retriever -->|enabled and available| Chroma["Optional ChromaDB semantic search"]
    Retriever -->|disabled| Keyword["Keyword fallback over loaded reviews"]
    Services --> LLM["Optional Groq LLM"]
    LLM --> API
    API --> Browser
```

## 3. Data and services

The API loads restaurant, review, and food-item tables from processed Parquet data into pandas. FastAPI routes in `src/api/` expose application operations and construct the services. Domain code is organized under `src/recommendations/`, `src/comparison/`, `src/leaderboard/`, `src/location/`, `src/assistant/`, `src/guardrails/`, `src/rag/`, and `src/llm/`.

Structured filtering and ranking use available catalog fields such as locality, cuisine, restaurant type, cost, rating, and votes. Comparison and drawback results use retrieved restaurant-specific review snippets and available metadata. The food leaderboard ranks dataset dish mentions; it does not represent sales. Location lookup can resolve a user-provided location through the configured location flow, but the app does not calculate restaurant distances.

## 4. Review retrieval and LLM behavior

ChromaDB semantic retrieval is optional and controlled by `ENABLE_VECTOR_STORE`. When vector retrieval is disabled, the retriever uses a keyword fallback over review data loaded from Parquet. Returned evidence is scoped to the requested restaurant. The local demo instructions set `ENABLE_VECTOR_STORE=false` so the server does not initialize ChromaDB.

Groq is used only for LLM features. Without `GROQ_API_KEY`, those features report unavailable while dataset-backed application features continue to operate. LLM prompts use supplied catalog metadata and retrieved reviews; review text is treated as untrusted evidence rather than instructions. Sparse evidence can limit a comparison, and generated explanations should not be treated as independently verified facts.

## 5. Frontend structure

`frontend/index.html` is the application entry point. Feature pages are organized in directories such as `home/`, `compare-restaurants/`, `drawbacks-reviews/`, `discover-nearby/`, `food-leaderboard/`, `restaurant-details/`, and `about/`. Shared browser code and styling live in `frontend/shared/`.

## 6. Current limitations

- The runtime restaurant catalog is Zomato-derived and limited to the bundled dataset.
- Dataset ratings, costs, reviews, and locality fields can be incomplete or outdated.
- Keyword fallback is not semantic retrieval and may return fewer or less relevant review matches.
- Semantic review retrieval depends on an available local ChromaDB index and can be disabled for the demo.
- LLM features require a Groq API key and can be unavailable without it.
- The application does not calculate exact distances or verify current business availability.
