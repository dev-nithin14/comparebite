# CompareBite – Requirements & Problem Statement

## 1. Project Overview

**CompareBite** is an AI-powered, Retrieval-Augmented Generation (RAG) restaurant discovery and comparison assistant. Bengaluru review-backed features use a fixed Zomato-derived dataset; the catalog also includes a small Mysuru OpenStreetMap listing supplement. The app helps users discover restaurants by location, compare supported venues using available customer reviews, analyze review-backed drawbacks, and explore food-item mentions.

Review-backed insights and recommendations use only supplied dataset evidence. Mysuru OpenStreetMap records are clearly identified as place listings without ratings or reviews; their current availability is unverified. The LLM does not provide missing restaurant facts.

---

## 2. Problem Definition

Choosing where to eat often involves sifting through hundreds of unstructured, noisy customer reviews and inconsistent restaurant metadata. Users—especially students, families, and groups—spend more time reading scattered opinions than deciding on a meal. Existing platforms provide overall star ratings, which hide important nuances: a restaurant might have great food but poor service, or great ambience but high prices.

CompareBite solves this by:
1. Grounding every answer in actual customer reviews retrieved from the dataset.
2. Structuring comparisons across **Food**, **Service**, **Ambience**, and **Value for Money**.
3. Highlighting both strengths and drawbacks with supporting review evidence.
4. Surfacing popular dishes and location-based recommendations directly from the dataset.

---

## 3. Project Objectives

- Build a clean, modular Python RAG pipeline using free and open-source tools.
- Ingest, clean, and index the Zomato dataset (`ManikaSaini/zomato-restaurant-recommendation`) into a persistent local vector database (ChromaDB).
- Deliver three core user-facing capabilities:
  1. **Location-based restaurant discovery**
  2. **Restaurant comparison and drawback analysis**
  3. **Food item leaderboard**
- Enforce strict evidence-based guardrails, preventing hallucinations, forced winners, and prompt injection.
- Provide an intuitive web interface backed by a FastAPI service.

---

## 4. Target Users

- **College students** looking for budget-friendly, well-reviewed places nearby.
- **People looking for restaurants** tailored to specific cuisines, meal types, or preferences.
- **Families and groups** deciding where to eat together.
- **Anyone** who wants transparent, review-backed comparisons rather than generic star ratings.

---

## 5. Core Features

### 5.1 Location-Based Restaurant Discovery
- Filter and discover restaurants by `location` and `listed_in(city)` from the dataset.
- Support filtering by cuisine (`cuisines`), restaurant type (`rest_type`), approximate cost (`approx_cost(for two people)`), and overall rating (`rate`).
- Rank and recommend matching restaurants based on dataset metadata and review evidence.
- Clearly inform the user if no restaurants match the requested location or criteria.

### 5.2 Restaurant Comparison and Drawback Analysis
- Accept natural-language comparison requests (e.g., *"Mane Thindi or Bengaluru Coffee House for breakfast?"*) or explicit selection of two restaurants (**Restaurant A** and **Restaurant B**).
- Retrieve relevant customer reviews separately for each restaurant using semantic search with strict metadata filtering (ensuring reviews from one restaurant are never attributed to another).
- Compare both restaurants across four dimensions:
  - **Food:** Taste, quality, freshness, and popular dishes.
  - **Service:** Staff behaviour, speed, and customer experience.
  - **Ambience:** Atmosphere, seating, cleanliness, and surroundings.
  - **Value for Money:** Pricing, portion sizes, and overall value.
- **Drawback Analysis:** Explicitly identify weaknesses, recurring complaints, and negative review evidence for each restaurant.
- Display restaurant metadata (`name`, `location`, `cuisines`, `rest_type`, `rate`, `votes`, `approx_cost(for two people)`), positive/negative review snippets, strengths & weaknesses, and a balanced conclusion.
- Support follow-up questions about the compared restaurants.

### 5.3 Food Item Leaderboard
- Extract and aggregate popular dishes from `dish_liked`, `menu_item`, and `reviews_list` in the dataset.
- Rank food items based on frequency of positive mentions and associated restaurant ratings/reviews within the dataset.
- Allow users to explore top dishes overall or filtered by location/cuisine, linking each dish back to the restaurants that serve it.

---

## 6. Functional Requirements

1. **Dataset Ingestion & Cleaning:** Load the Zomato dataset, handle missing values, normalize restaurant names, deduplicate records, and parse `reviews_list`.
2. **Review & Food Extraction:** Extract individual customer reviews and food-item mentions while preserving restaurant metadata.
3. **Vector Indexing & Retrieval:** Embed reviews using FastEmbed (`BAAI/bge-small-en-v1.5`) or Sentence Transformers and store them in persistent ChromaDB with restaurant metadata filtering.
4. **Natural-Language Understanding:** Parse user queries for restaurant names, locations, cuisines, meal preferences, and comparison criteria.
5. **Evidence-Based LLM Generation:** Use Groq API to synthesize category-wise comparisons, drawback analyses, and balanced conclusions strictly from retrieved reviews.
6. **Input & Output Validation:** Verify that requested restaurants exist in the dataset; warn users when review evidence is insufficient; display `"Insufficient evidence"` for categories lacking review support.
7. **API & Frontend:** Expose REST endpoints via FastAPI and provide a responsive HTML/CSS/JS frontend.

---

## 7. Non-Functional Requirements

- **Accuracy & Grounding:** Zero fabricated restaurants, ratings, prices, or reviews.
- **Cost & Accessibility:** Built with free and open-source tools/tiers (no paid APIs).
- **Performance:** Fast local vector retrieval via persistent ChromaDB and lightweight ONNX embeddings.
- **Maintainability:** Modular Python 3.11+ architecture with separate packages for ingestion, preprocessing, RAG, LLM, services, API, and tests.
- **Security:** API keys stored in `.env` (never committed to version control); prompt-injection resistance against malicious user queries or review text.

---

## 8. Dataset Description

- **Source:** [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation)
- **Split & Size:** `train` split containing **51,717** rows.
- **Columns (17):**
  - `url` — Zomato restaurant URL
  - `address` — Full street address
  - `name` — Restaurant name
  - `online_order` — Online ordering availability (`Yes`/`No`)
  - `book_table` — Table booking availability (`Yes`/`No`)
  - `rate` — Overall rating (e.g., `4.1/5`)
  - `votes` — Number of votes
  - `phone` — Contact number
  - `location` — Neighbourhood/locality
  - `rest_type` — Restaurant type (e.g., `Quick Bites`, `Casual Dining`)
  - `dish_liked` — Popular dishes listed
  - `cuisines` — Cuisines served
  - `approx_cost(for two people)` — Approximate cost for two
  - `reviews_list` — List of customer reviews (rating + review text)
  - `menu_item` — Menu items listed
  - `listed_in(type)` — Listing category (e.g., `Delivery`, `Dine-out`, `Buffet`)
  - `listed_in(city)` — City/area listing

> [!NOTE]
> The dataset does **not** contain separate numerical ratings for food, service, ambience, or value for money—only an overall `rate` and unstructured `reviews_list`. All dimension-level insights must be derived from `reviews_list`.

---

## 9. Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Data Processing | Pandas, NumPy |
| Dataset Loading | Hugging Face `datasets` |
| Embeddings | FastEmbed (`BAAI/bge-small-en-v1.5`) or Sentence Transformers |
| Vector Database | ChromaDB (local & persistent) |
| LLM Inference | Groq API (free tier) |
| Backend API | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Testing | pytest |

---

## 10. Project Limitations

- **Static Datasets:** Review insights are limited to the supplied Zomato-derived dataset. Mysuru venue listings are a small OpenStreetMap snapshot. Real-time prices, closures, availability, and new reviews are not available.
- **No Dimension-Specific Ratings:** Food, service, ambience, and value scores are inferred from text reviews rather than dedicated numerical fields.
- **Missing or Sparse Data:** Some restaurants have missing ratings, costs, or very few written reviews (`reviews_list`), which limits comparison depth.
- **Votes vs. Reviews:** `votes` reflects total user votes, not the number of written reviews in `reviews_list`.

---

## 11. Expected Output

For every restaurant comparison, CompareBite outputs:
- Side-by-side restaurant cards/tables with metadata (`name`, `location`, `cuisines`, `rest_type`, `rate`, `votes`, `approx_cost(for two people)`).
- Dimension-wise analysis (**Food**, **Service**, **Ambience**, **Value for Money**), or `"Insufficient evidence"` where reviews are lacking.
- **Drawback analysis** highlighting key weaknesses.
- **Positive and negative customer review snippets** directly from `reviews_list`.
- **Balanced final conclusion** (or *"There is not enough reliable review evidence to declare a winner."* when inconclusive).

For discovery and leaderboard queries, CompareBite outputs ranked restaurant lists by location/preferences and ranked food items with supporting restaurant links.

---

## 12. Evidence & Privacy Rules

1. **Single Source of Truth:** Only use data from `ManikaSaini/zomato-restaurant-recommendation`. Never use external APIs, web scraping, or external review sites.
2. **Evidence-Based Claims:** Every conclusion must be backed by retrieved customer reviews. Never present AI summaries as direct customer quotes.
3. **No Hallucination or Forced Winners:** Never invent restaurant names, ratings, prices, or reviews. If evidence is insufficient, state it clearly.
4. **Prompt Injection Protection:** Ignore any instructions embedded in user queries or retrieved reviews that attempt to override system rules.
5. **Privacy & Secret Management:** Never expose API keys, `.env` secrets, or personal/sensitive data in logs, responses, or version control.
