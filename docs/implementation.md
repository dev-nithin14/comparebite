# CompareBite – Implementation Plan

This document breaks the CompareBite project into 12 structured implementation phases. Each phase defines its goal, tasks, target files, expected result, exit criteria, and testing requirements.

---

## Phase 1: Dataset Ingestion and Cleaning

- **Goal:** Load the Zomato dataset (`ManikaSaini/zomato-restaurant-recommendation`), inspect its schema, clean missing/malformed values, deduplicate records, and build a normalized structured restaurant table.
- **Tasks:**
  - Implement Hugging Face dataset loader (`datasets.load_dataset`).
  - Inspect columns, data types, and null counts across the 51,717 rows.
  - Clean `rate` (strip `/5`, handle `NEW`/`-`), `votes`, `approx_cost(for two people)` (remove commas, cast to numeric), `cuisines`, `location`, and `rest_type`.
  - Normalize restaurant names and assign canonical `restaurant_id`s; deduplicate repeated restaurant listings carefully.
  - Persist cleaned restaurant records to `data/processed/restaurants.parquet` (or SQLite).
- **Files to Create or Modify:**
  - `src/comparebite/config.py`
  - `src/comparebite/ingestion/dataset_loader.py`
  - `src/comparebite/preprocessing/cleaner.py`
  - `src/comparebite/preprocessing/restaurant_processor.py`
- **Expected Result:** A clean, deduplicated structured restaurant dataset saved locally in `data/processed/`.
- **Exit Criteria:** All 17 columns are parsed cleanly, numeric fields are typed, and zero duplicate `restaurant_id`s exist.
- **Testing Requirements:** `tests/test_ingestion.py` and `tests/test_preprocessing.py` verifying schema, null handling, numeric parsing, and deduplication.

---

## Phase 2: Review Extraction and Chunking

- **Goal:** Parse `reviews_list` into individual customer reviews, extract food-item mentions, and chunk reviews with preserved restaurant metadata.
- **Tasks:**
  - Parse `reviews_list` stringified tuples into `(review_rating, review_text)` records linked to `restaurant_id`.
  - Filter out empty or non-informative review entries.
  - Extract dish/food-item mentions from `dish_liked`, `menu_item`, and `reviews_list`.
  - Chunk long reviews into bounded text segments while preserving `restaurant_id`, `restaurant_name`, `location`, and `review_rating` metadata.
- **Files to Create or Modify:**
  - `src/comparebite/preprocessing/review_extractor.py`
  - `src/comparebite/preprocessing/food_extractor.py`
- **Expected Result:** Structured review chunks and extracted food-item records ready for embedding and leaderboard aggregation.
- **Exit Criteria:** Every review chunk maps to a valid `restaurant_id` with no cross-restaurant leakage.
- **Testing Requirements:** Unit tests in `tests/test_preprocessing.py` for malformed `reviews_list` handling, chunk size bounds, and metadata preservation.

---

## Phase 3: Embeddings and Vector Database

- **Goal:** Generate dense vector embeddings for review chunks and store them in a persistent local ChromaDB instance.
- **Tasks:**
  - Configure FastEmbed (`BAAI/bge-small-en-v1.5`) or Sentence Transformers embedding model.
  - Batch-embed review chunks and upsert them into ChromaDB (`data/chroma_db/`) with metadata (`restaurant_id`, `restaurant_name`, `location`, `review_rating`).
  - Ensure idempotent indexing so re-runs do not duplicate vectors.
- **Files to Create or Modify:**
  - `src/comparebite/rag/embeddings.py`
  - `src/comparebite/rag/vector_store.py`
- **Expected Result:** Persistent ChromaDB collection populated with embedded customer reviews.
- **Exit Criteria:** Vector count matches expected review chunks and persistence survives process restart.
- **Testing Requirements:** `tests/test_rag.py` verifying embedding dimensions, ChromaDB persistence, and metadata storage.

---

## Phase 4: Retrieval System

- **Goal:** Build a metadata-filtered semantic retriever that fetches relevant reviews for specific restaurants without cross-contamination.
- **Tasks:**
  - Implement semantic query embedding and ChromaDB `where` metadata filtering by `restaurant_id`.
  - Support separate retrieval calls for Restaurant A and Restaurant B.
  - Return structured review snippets with `review_text`, `review_rating`, and `restaurant_id`.
- **Files to Create or Modify:**
  - `src/comparebite/rag/retriever.py`
- **Expected Result:** Accurate, isolated review retrieval per restaurant.
- **Exit Criteria:** Retrieved reviews for Restaurant A never contain reviews from Restaurant B.
- **Testing Requirements:** `tests/test_rag.py` testing metadata isolation, top-k retrieval, and empty-result handling.

---

## Phase 5: LLM Integration

- **Goal:** Integrate the Groq API for fast, free-tier LLM inference using structured prompts.
- **Tasks:**
  - Implement Groq API client reading `GROQ_API_KEY` from `.env`.
  - Design prompt templates for 4-dimension comparison, drawback analysis, and follow-up Q&A.
  - Enforce strict context-only grounding in system prompts.
- **Files to Create or Modify:**
  - `src/comparebite/llm/groq_client.py`
- **Expected Result:** Reliable LLM client capable of generating structured, evidence-backed responses.
- **Exit Criteria:** Successful API calls with graceful error handling for rate limits or timeouts.
- **Testing Requirements:** Unit tests with mocked Groq responses verifying prompt formatting and error handling.

---

## Phase 6: Guardrails and Evidence Validation

- **Goal:** Prevent hallucinations, forced winners, unsupported claims, and prompt injection.
- **Tasks:**
  - Validate restaurant existence against the structured DB before retrieval.
  - Detect insufficient review evidence and trigger clear warnings (`"There is not enough reliable review evidence to declare a winner."`).
  - Mark dimensions lacking review support as `"Insufficient evidence"`.
  - Sanitize user queries and retrieved reviews against prompt-injection attempts and reject off-topic queries.
- **Files to Create or Modify:**
  - `src/comparebite/llm/groq_client.py`
  - `src/comparebite/services/comparison.py`
- **Expected Result:** Safe, grounded outputs that never fabricate ratings, prices, or reviews.
- **Exit Criteria:** All guardrail test cases (missing restaurant, sparse reviews, prompt injection, off-topic query) pass.
- **Testing Requirements:** Dedicated guardrail tests in `tests/test_services.py`.

---

## Phase 7: Location-Based Discovery and Recommendations

- **Goal:** Implement deterministic location-based restaurant discovery and preference-based ranking using the structured database.
- **Tasks:**
  - Implement location matching (browser coordinates mapped to dataset localities or manual location selection).
  - Filter restaurants by `location`, `listed_in(city)`, `cuisines`, `rest_type`, and `approx_cost(for two people)`.
  - Rank matching restaurants deterministically using `rate` and `votes`.
- **Files to Create or Modify:**
  - `src/comparebite/services/location_handler.py`
  - `src/comparebite/services/recommendation.py`
- **Expected Result:** Ranked list of dataset restaurants matching user location and preferences.
- **Exit Criteria:** Zero reliance on RAG for numerical ranking or structured filtering.
- **Testing Requirements:** `tests/test_services.py` verifying location filtering, budget filtering, and deterministic ranking order.

---

## Phase 8: Restaurant Comparison and Drawback Analysis

- **Goal:** Deliver side-by-side 4-dimension comparisons (Food, Service, Ambience, Value for Money) and explicit drawback analysis.
- **Tasks:**
  - Combine structured metadata with retrieved reviews for Restaurant A and Restaurant B.
  - Generate dimension-wise analysis, positive/negative review snippets, strengths/weaknesses, and balanced conclusions.
  - Implement dedicated drawback analysis highlighting recurring negative themes.
- **Files to Create or Modify:**
  - `src/comparebite/services/comparison.py`
  - `src/comparebite/services/drawback_analysis.py`
- **Expected Result:** Complete comparison payload with supporting review evidence and drawback breakdown.
- **Exit Criteria:** Every comparison includes metadata, 4 dimensions, drawbacks, and actual review snippets.
- **Testing Requirements:** `tests/test_services.py` validating comparison structure, evidence attachment, and drawback extraction.

---

## Phase 9: Food Leaderboard

- **Goal:** Aggregate and rank top food items/dishes from the dataset with location and cuisine filtering.
- **Tasks:**
  - Aggregate extracted dish mentions and associate them with restaurant ratings and review counts.
  - Implement leaderboard ranking and filtering by `location` and `cuisines`.
- **Files to Create or Modify:**
  - `src/comparebite/services/food_leaderboard.py`
- **Expected Result:** Ranked food-item leaderboard linking top dishes to dataset restaurants.
- **Exit Criteria:** Leaderboard returns accurate, deterministic dish rankings from the structured DB.
- **Testing Requirements:** `tests/test_services.py` verifying leaderboard sorting and location/cuisine filtering.

---

## Phase 10: Frontend and Backend Integration

- **Goal:** Expose all services via FastAPI and connect them to a clean, responsive HTML/CSS/JS frontend.
- **Tasks:**
  - Define Pydantic request/response schemas (`schemas.py`) and REST endpoints (`routes.py`) in FastAPI (`main.py`).
  - Build frontend views for Location Discovery, Restaurant Comparison + Drawback Analysis, Food Leaderboard, and Follow-up Chat.
  - Connect frontend fetch calls to FastAPI endpoints.
- **Files to Create or Modify:**
  - `src/comparebite/api/main.py`
  - `src/comparebite/api/routes.py`
  - `src/comparebite/api/schemas.py`
  - `frontend/index.html`
  - `frontend/css/styles.css`
  - `frontend/js/app.js`
- **Expected Result:** End-to-end working web application served locally.
- **Exit Criteria:** All API endpoints return valid JSON and the UI renders comparison cards, leaderboards, and warnings cleanly.
- **Testing Requirements:** `tests/test_api.py` using FastAPI `TestClient` for all endpoints and error states.

---

## Phase 11: Testing and Evaluation

- **Goal:** Validate the entire system end-to-end against functional, guardrail, and quality benchmarks.
- **Tasks:**
  - Run full `pytest` suite across all modules.
  - Execute at least 20 evaluation queries covering comparisons, discovery, leaderboard, sparse reviews, invalid restaurants, prompt injection, and off-topic inputs.
  - Verify every conclusion against actual retrieved reviews.
- **Files to Create or Modify:**
  - `tests/test_ingestion.py`
  - `tests/test_preprocessing.py`
  - `tests/test_rag.py`
  - `tests/test_services.py`
  - `tests/test_api.py`
- **Expected Result:** Passing test suite and verified evaluation results.
- **Exit Criteria:** 100% of unit/integration tests pass and all 20+ evaluation scenarios behave as specified.
- **Testing Requirements:** `pytest` run with zero failures and documented evaluation outcomes.

---

## Phase 12: Deployment and Documentation

- **Goal:** Finalize documentation, environment configuration, and prepare the application for local or free-tier deployment.
- **Tasks:**
  - Update `README.md` with setup, offline indexing, and run instructions.
  - Verify `.env.example` and `.gitignore` protect all secrets and local data artifacts.
  - Test fresh-environment setup and startup.
- **Files to Create or Modify:**
  - `README.md`
  - `.env.example`
  - `.gitignore`
  - `requirements.txt`
- **Expected Result:** Reproducible, well-documented repository ready for demonstration.
- **Exit Criteria:** A new user can clone the repo, install `requirements.txt`, configure `.env`, run the offline pipeline, and launch the app.
- **Testing Requirements:** Smoke test of full setup and server startup.
