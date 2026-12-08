# CompareBite – System Architecture

## 1. Architectural Overview

CompareBite uses a **hybrid architecture** that separates deterministic structured data operations from semantic review retrieval and LLM synthesis:

- **Structured Restaurant Database (SQLite / Parquet / Pandas):** Handles exact metadata lookups, location filtering, cuisine/budget filtering, numerical ranking, and food-item leaderboard aggregations.
- **Vector Database (ChromaDB):** Stores chunked, embedded customer reviews with restaurant metadata (`restaurant_id`, `restaurant_name`, `location`) for semantic search.
- **LLM (Groq API):** Synthesizes evidence-based explanations, 4-dimension comparisons (Food, Service, Ambience, Value for Money), and drawback analyses strictly from retrieved review chunks and structured metadata.

> [!IMPORTANT]
> **Separation of Concerns:** RAG is **never** used as a replacement for structured filtering or numerical ranking. Filtering by location, cost, cuisine, or rating—and ranking restaurants or food items—is performed deterministically on the structured database. RAG is used exclusively to retrieve relevant customer review evidence for qualitative analysis.

---

## 2. High-Level System Diagram

```mermaid
flowchart LR
    subgraph Offline["Offline Data & Indexing Pipeline"]
        HF["Hugging Face Dataset"] --> Clean["Cleaning & Normalization"]
        Clean --> StructDB[("Structured Restaurant DB")]
        Clean --> RevExt["Review & Food Extraction"]
        RevExt --> Chunk["Chunking & Embeddings"]
        Chunk --> Chroma[("ChromaDB Vector Store")]
    end

    subgraph Online["Online Query & Serving Pipeline"]
        UI["Frontend (HTML/CSS/JS)"] --> API["FastAPI Backend"]
        API --> Loc["Location & Preference Filter"]
        Loc --> StructDB
        API --> Ret["Semantic Review Retriever"]
        Ret --> Chroma
        StructDB --> Services["Comparison / Drawback / Leaderboard"]
        Ret --> Services
        Services --> LLM["Groq LLM Synthesis"]
        LLM --> API
        API --> UI
    end
```

---

## 3. Offline Pipeline

The offline pipeline runs once (or on dataset refresh) to transform the raw Hugging Face dataset (`ManikaSaini/zomato-restaurant-recommendation`) into query-ready structured and vector stores.

```mermaid
flowchart TD
    A["1. Dataset Fetching (HF datasets)"] --> B["2. Dataset Inspection (Schema, Nulls, Types)"]
    B --> C["3. Data Cleaning (Missing values, Deduplication)"]
    C --> D["4. Restaurant Normalization (Canonical IDs & Names)"]
    D --> E["5. Review Extraction (Parse reviews_list)"]
    D --> F["6. Food-Item Extraction (dish_liked, menu_item, reviews)"]
    D --> J["10. Structured Restaurant DB (Metadata & Food Aggregations)"]
    E --> G["7. Chunking (Review chunks + Restaurant metadata)"]
    G --> H["8. Embedding Generation (FastEmbed BAAI/bge-small-en-v1.5)"]
    H --> I["9. Vector Database Storage (ChromaDB Persistent)"]
```

### Offline Stages

1. **Dataset Fetching:** Load `ManikaSaini/zomato-restaurant-recommendation` via Hugging Face `datasets` without manual downloads.
2. **Dataset Inspection:** Verify the 17 columns, data types, missing value distributions, and `reviews_list` format.
3. **Data Cleaning:** Handle missing `rate`, `votes`, `approx_cost(for two people)`, and `reviews_list`; remove duplicate restaurant entries carefully.
4. **Restaurant Normalization:** Assign canonical `restaurant_id`s, normalize restaurant names, and standardize `location`, `cuisines`, and numeric fields (`rate`, `votes`, `cost`).
5. **Review Extraction:** Parse `reviews_list` into individual `(rating, review_text)` records linked to `restaurant_id`.
6. **Food-Item Extraction:** Extract and normalize dish names from `dish_liked`, `menu_item`, and review text for the Food Leaderboard.
7. **Chunking:** Split long reviews into bounded chunks while preserving `restaurant_id`, `restaurant_name`, `location`, and review rating as metadata.
8. **Embedding Generation:** Generate dense vector embeddings using FastEmbed (`BAAI/bge-small-en-v1.5`) or Sentence Transformers.
9. **Vector Database Storage:** Persist embeddings and metadata in local ChromaDB.
10. **Structured Restaurant Database:** Store normalized restaurant records and aggregated dish/food-item statistics for fast deterministic queries.

---

## 4. Online Pipeline

The online pipeline handles live user requests through the FastAPI backend and returns grounded responses to the frontend.

```mermaid
flowchart TD
    U["1. User Input (Query / Selection)"] --> L["2. Location (Browser Permission or Manual)"]
    L --> P["3. Food & Dining Preferences"]
    P --> D["4. Restaurant Discovery (Structured Filter & Rank)"]
    P --> R["5. Restaurant Retrieval (Exact / Fuzzy Name Match)"]
    R --> V["6. Review Retrieval (ChromaDB + Metadata Filter)"]
    D --> S["7. Comparison / Drawback / Leaderboard Services"]
    V --> S
    S --> G["8. LLM-Generated Explanations (Groq API)"]
    G --> F["9. Frontend Response (Cards, Tables, Evidence)"]
```

### Online Stages

1. **User Input:** Natural-language query (e.g., *"Compare Mane Thindi and Bengaluru Coffee House for breakfast"*) or UI selection.
2. **Location Permission or Manual Location:** Accept browser geolocation (mapped to dataset `location`/`listed_in(city)`) or manual location selection.
3. **Food Preference Selection:** Capture cuisine, meal type (breakfast/lunch/dinner), budget, or specific dish preferences.
4. **Restaurant Discovery:** Query the **Structured Restaurant DB** using SQL/Pandas filtering (location, cuisine, cost, `rest_type`) and deterministic numerical ranking (`rate`, `votes`).
5. **Restaurant Retrieval:** Validate and resolve requested restaurant names against the structured DB; return clear errors if a restaurant is missing.
6. **Review Retrieval:** Query **ChromaDB** with strict `where={"restaurant_id": ...}` metadata filtering so reviews from Restaurant A never leak into Restaurant B.
7. **Core Analytical Services:**
   - **Restaurant Comparison:** Group retrieved reviews for Restaurant A and B across Food, Service, Ambience, and Value for Money.
   - **Drawback Analysis:** Surface recurring negative review evidence and weaknesses for each restaurant.
   - **Food Leaderboard:** Query pre-aggregated dish rankings from the structured DB, filtered by location or cuisine.
8. **LLM-Generated Explanations:** Pass structured metadata + retrieved review snippets to Groq API with strict grounding and prompt-injection guardrails.
9. **Frontend Response:** Render side-by-side comparison cards, drawback highlights, food leaderboard tables, and actual customer review snippets.

---

## 5. How Recommendation, Structured DB, and RAG Work Together

| Component | Responsibility | What It Does **Not** Do |
|---|---|---|
| **Structured Restaurant DB** | Exact filtering (location, cuisine, cost), numerical ranking (`rate`, `votes`), existence validation, and Food Leaderboard aggregation. | Does not perform semantic search over unstructured review text. |
| **Recommendation & Ranking** | Scores and ranks candidate restaurants deterministically using structured attributes (rating, votes, budget fit, location match). | Does not rely on LLM memory or vector similarity to rank numbers. |
| **RAG Pipeline (ChromaDB + Groq)** | Retrieves relevant customer review snippets per restaurant and synthesizes 4-dimension comparisons, drawback analysis, and evidence-backed explanations. | Never filters/ranks the entire catalog numerically or invents missing metadata. |
