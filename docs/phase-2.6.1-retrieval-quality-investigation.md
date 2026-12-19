# CompareBite Phase 2.6.1 — Read-only Retrieval Quality Investigation

**Date:** 2026-12-10  
**Scope:** Inspect Phase 2.6 saved results and current retrieval/comparison source. No indexing, retrieval queries, database writes, code changes, or application integration were performed.  
**Candidate:** `data/chroma_db_recovery_candidate/`  
**Overall finding:** The candidate is technically sound with respect to the Phase 2.6 checks for persistence, vector count, IDs, metadata, dimensions, and restaurant isolation. Retrieval quality is mixed, and the current comparison evidence-selection logic has confirmed category leakage risks. Relevance improvements and candidate-backed comparison tests should precede any integration.

## 1. Phase 2.6 baseline

The existing checkpoint, `phase-2.6-chromadb-recovery-candidate-checkpoint.md`, reports:

- 182,484 generated chunks and 182,484 stored vectors.
- 182,484 unique generated and stored chunk IDs, with no missing, unexpected, or duplicate IDs.
- Metadata checked for all 182,484 records: no missing restaurant or review IDs and no chunk-ID-to-review/restaurant metadata mismatches.
- Collection `comparebite_reviews`, cosine distance, 384 dimensions.
- FastEmbed 0.9.1 with `BAAI/bge-small-en-v1.5`; query, document, and stored dimensions all 384.
- Fresh-process reopening and queries succeeded.
- The eight direct semantic queries each returned five results, all filtered to the requested restaurant, with valid chunk/review IDs. No result set repeated a review ID.
- The checkpoint flags weak Bengaluru Coffee House service evidence, mixed ambience results, and near-duplicate text associated with distinct review IDs.

The Phase 2.6 test called `ReviewVectorStore.query_restaurant_reviews()` directly. It therefore did not exercise `ComparisonService`'s complaint probe, dimension gate, evidence merge, sentiment grouping, or API fallback path. The queries used for those direct tests were:

- Food: “food quality, taste, freshness, and flavour of the dishes”
- Service: “staff behaviour, service speed, friendliness, and hospitality”
- Ambience: “atmosphere, seating, decor, crowd, and noise level”
- Value: “value for money, prices, affordability, and portion size”

These are not identical to the current `ASPECT_QUERIES` strings used by the comparison service.

## 2. Eight retrieval combinations

Assessments below use the saved Phase 2.6 result excerpts and summaries. They are qualitative observations, not relevance scores. Restaurant isolation and ID validity passed for every combination in Phase 2.6.

| Restaurant / category | Relevance and support in recorded results | Repetition / specificity | Assessment |
|---|---|---|---|
| **Bengaluru Coffee House — Food** | Retrieved text includes a review listing dishes tried, plus “I like the coffee here” and “the masala dosa is good.” This supports food/drink evidence. | Coffee/dosa text appears in very similar wording under separate review IDs. Other text is more general than a specific dish assessment. | Mostly relevant; usable food evidence exists, but repeated text reduces variety. |
| **Bengaluru Coffee House — Service** | Results include food-focused reviews and delivery comments such as “Zomato delivery was super fast.” That supports delivery speed, not necessarily in-restaurant staff/service. The excerpted results do not provide strong staff-behaviour evidence. | Coffee/dosa review text recurs; several hits appear to have been selected for broad semantic associations rather than service claims. | Weak for dine-in service; delivery evidence must be explicitly distinguished from restaurant service. |
| **Bengaluru Coffee House — Ambience** | “A bit crowded in the evenings” is relevant. Other returned excerpts emphasize food, coffee, or delivery rather than atmosphere, seating, or decor. | Coffee/dosa content recurs across hits. The evidence base is not sufficiently varied to characterize ambience confidently. | Mixed and only partly specific. |
| **Bengaluru Coffee House — Value** | “Food here is very well priced” and a delivery review mentioning “correct price” support value/price. Some coffee, food, and delivery excerpts provide little direct price evidence. | Repeated coffee/dosa evidence is not independently useful for value. | Relevant evidence exists, but the result list is not consistently value-specific. |
| **Mane Thindi — Food** | “Food tastes good,” “open dosa is too good,” and breakfast/dish references support the requested category. | Some results also discuss service or price, which is natural for multi-topic reviews. | Good relevant evidence, though not every returned result is exclusively about food. |
| **Mane Thindi — Service** | “Very fast service” and a comment that “the service is poor” support service. Other results mention food, crowding, or maintenance. | Results contain mixed-topic review text; the evidence is not all service-specific. | Relevant evidence exists, including positive and negative service, but the set is mixed. |
| **Mane Thindi — Ambience** | “No seating place,” cleanliness, and weekend crowding are relevant to the physical experience. Some results also focus on food, service, parking, or neighboring businesses. | Category evidence is embedded in multi-aspect comments rather than isolated statements. | Reasonably relevant for seating/crowding, with mixed specificity. |
| **Mane Thindi — Value** | “Price is also less,” “cheap,” and “good for what it costs” are direct value evidence. Dosa/ghee and crowding excerpts are less clearly about price. | A few useful price statements are present, but not all top results directly support value. | Relevant evidence exists; selection is not uniformly value-specific. |

### Isolation and sufficiency

- **Isolation:** Phase 2.6 confirmed all five results in each of the eight queries belonged to the requested restaurant. No restaurant leakage was observed.
- **IDs:** All returned chunk and review IDs were valid against the generated chunk set.
- **Duplicate handling:** No repeated review ID occurred within a single top-five result set. However, near-identical coffee/dosa text occurs under different source review IDs. Existing ID-based deduplication cannot recognize same-text copies whose source IDs differ.
- **Comparison sufficiency:** Top-five retrieval returning results is not itself proof of dimension sufficiency. Weak service evidence for Bengaluru Coffee House is not enough to support a dine-in service comparison. Value/ambience for the same restaurant and the mixed Mane Thindi results also warrant category filtering before summaries are treated as dimension-specific.
- A nonexistent restaurant query and blank-query guard returned empty results in Phase 2.6.

## 3. Retrieval pipeline findings

### Query construction and embedding

- `src/rag/retriever.py`, `ASPECT_QUERIES` and `ReviewRetriever.retrieve_aspect_reviews()`, map `food`, `service`, `ambience`, `value`, and `hygiene` to short keyword-like phrases. Unknown aspect names fall back to the raw aspect string.
- `src/comparison/comparison_service.py`, `ComparisonService._analyze_restaurant_dimensions()`, calls `retrieve_aspect_reviews(..., top_k=10)` for each comparison dimension.
- The direct Phase 2.6 evaluation used longer, more descriptive test queries, so it did not exactly reproduce the comparison service's aspect-query behavior.
- `src/rag/embeddings.py`, `EmbeddingModel.embed_query()` and `embed_documents()`, uses FastEmbed `BAAI/bge-small-en-v1.5`; both paths use the model's `embed()` method. The Phase 2.6 384-dimensional query/document/stored vector checks passed.
- This investigation found no evidence that an embedding incompatibility or dimension mismatch caused the observed relevance limitations. Whether different query phrasing or a query instruction would help is a hypothesis, not an established cause.

### Similarity, top-k, metadata, and restaurant filtering

- `src/rag/vector_store.py`, `ReviewVectorStore.__init__()`, creates/opens collection `comparebite_reviews` with `hnsw:space=cosine`.
- `ReviewVectorStore.query_restaurant_reviews()` embeds the query and asks Chroma for `n_results=top_k`, with `where={"restaurant_id": restaurant_id}`. It returns IDs, documents, metadata, and distances without applying a relevance threshold or category filter.
- The store's metadata schema includes restaurant ID/name and review ID plus review attributes; it does not include a category/aspect label.
- `src/rag/retriever.py`, `ReviewRetriever.retrieve_for_restaurant()`, defensively rejects vector results whose metadata restaurant ID differs from the requested ID. Phase 2.6 observed isolation working. This is restaurant isolation, not category validation.
- `top_k` is 10 for each aspect query in comparison, plus a separate probe of up to four results. There is no score/distance cutoff in the retrieval method; the nearest items are returned even when their topic match is weak.

### Dimension gates and evidence merging

- `src/comparison/comparison_service.py`, `DIMENSION_KEYWORDS`, declares broad substring lists. Examples include `coffee`/`dosa` for food, `clean`/`place` for ambience, and `worth`/`portion` for value.
- In `ComparisonService._analyze_restaurant_dimensions()`, every dimension gets an additional query of the form `"{dim} complaint slow bad overpriced poor"` with `top_k=4`. This query is generic and reuses words such as `slow`, `bad`, `overpriced`, and `poor` across dimensions.
- The aspect results and complaint-probe results are concatenated. They are deduplicated by `review_id` (falling back to `chunk_id`) **within that dimension**, but are not filtered to remove off-topic evidence.
- `src/guardrails/evidence.py`, `has_dimension_evidence()`, returns true if any single review contains any configured keyword. It is a presence gate, not a relevance filter or validation of every item.
- Once the gate passes, `ComparisonService._analyze_restaurant_dimensions()` places `merged[:4]` directly in `evidence` and divides the full `merged` set into positive/negative by overall review rating. It does not first retain only category-matching reviews. Summary counts therefore describe retrieved reviews, not necessarily dimension-specific statements.
- A global `seen_ids` set deduplicates `all_reviews` across dimensions for the overall comparison sufficiency count, but does not prevent the same review from appearing in multiple dimension evidence lists. Cross-dimension overlap can be legitimate for a review that truly discusses several aspects; the confirmed issue is that category membership is not validated per claim.

### API fallback path

- `src/api/routes.py`, `AppContext.__init__()`, builds `ReviewRetriever` with both the vector store and a `reviews_df` loaded from `demo_reviews.parquet`.
- `ReviewRetriever.retrieve_for_restaurant()` catches vector retrieval exceptions and falls back to keyword retrieval when there are indexed review positions. Returned reviews are marked `keyword_fallback`; this is not semantic retrieval. The Phase 2.6 direct candidate queries bypassed this fallback path.
- API initialization uses the default store path, not the recovery candidate. The candidate has not been integrated or tested through the API.

## 4. Root causes and hypotheses

### Confirmed causes / design limitations

1. **Category query returns nearest items without a relevance cutoff.**  
   **Evidence:** Phase 2.6 returned food/delivery excerpts for Bengaluru Coffee House service and food/delivery excerpts for its ambience query.  
   **Code:** `src/rag/vector_store.py`, `ReviewVectorStore.query_restaurant_reviews()`.  
   **Type/scope:** Retrieval-parameter and category-filtering limitation; applies system-wide, though visible examples differ by restaurant. Cosine ordering is relative to the restaurant's candidates; the method does not reject weak matches.

2. **The comparison evidence gate does not filter evidence by category.**  
   **Evidence:** Code directly stores `merged[:4]` after `has_dimension_evidence()` checks whether any one review has any dimension keyword. Thus unrelated members of the merged set remain eligible as evidence.  
   **Code:** `src/guardrails/evidence.py`, `has_dimension_evidence()`; `src/comparison/comparison_service.py`, `ComparisonService._analyze_restaurant_dimensions()`.  
   **Type/scope:** Evidence-filtering issue; applies system-wide. It can allow unrelated evidence into a category whenever one broad keyword match opens the gate.

3. **Complaint probes are broad and shared across dimensions.**  
   **Evidence:** Every dimension uses the same generic complaint words (`slow`, `bad`, `overpriced`, `poor`) and merges those results into its aspect results.  
   **Code:** `src/comparison/comparison_service.py`, `ComparisonService._analyze_restaurant_dimensions()`.  
   **Type/scope:** Query-wording/evidence-merge issue; applies system-wide and may produce inter-category contamination.

4. **Keyword lists are broad substring checks, not aspect classifiers.**  
   **Evidence:** Terms such as `place`, `clean`, `coffee`, `dosa`, and `worth` can match text without establishing the relevant aspect claim.  
   **Code:** `src/comparison/comparison_service.py`, `DIMENSION_KEYWORDS`; `src/guardrails/evidence.py`, `has_dimension_evidence()`.  
   **Type/scope:** Evidence-filtering issue; system-wide. It is especially consequential for ambience/cleanliness and service/value words that can co-occur with food comments.

5. **ID deduplication does not remove duplicate text with distinct review IDs.**  
   **Evidence:** Phase 2.6 recorded near-identical Bengaluru Coffee House coffee/dosa excerpts under different review IDs, while no duplicate IDs occurred in a result set.  
   **Code:** `src/rag/chunking.py`, `chunk_reviews_dataframe()` uses chunk IDs derived from restaurant ID, source review ID, chunk index, and text; `ComparisonService._analyze_restaurant_dimensions()` deduplicates by review ID/chunk ID.  
   **Type/scope:** Duplicate handling/data issue; any restaurant with copied/repeated source text may be affected. It does not indicate duplicate vector IDs or a corrupted candidate.

6. **The candidate retrieval results are not a test of the full comparison evidence pipeline.**  
   **Evidence:** The recorded Phase 2.6 tests called the vector store directly with explicit queries; they did not invoke comparison's aspect mapping, complaint probes, broad gate, or API wiring.  
   **Code:** Direct query interface in `src/rag/vector_store.py`; application aggregation in `src/comparison/comparison_service.py`; wiring in `src/api/routes.py`, `AppContext.__init__()`.  
   **Type/scope:** Test-coverage/integration gap; system-wide. The Phase 2.6 relevance observations apply to those direct queries; exact final API evidence behavior remains unverified against the candidate.

### Hypotheses requiring a separately approved test

- More specific, natural-language query wording may improve ranking, but the existing eight-query sample is too small to attribute relevance failures to wording alone.
- A category-aware reranker or classifier may improve precision, but must be evaluated against reviewed examples and must not discard legitimate multi-aspect reviews without preserving their category-specific supporting spans.
- Deduplicating normalized text could reduce repeated evidence, but can incorrectly collapse distinct customer experiences. Similarity thresholds and identity-preserving dedupe rules need explicit evaluation.
- Query instructions or changing embedding configuration may or may not help. There is no evidence here requiring a model change; preserve the current model unless controlled offline evaluation demonstrates a material benefit.

## 5. Prioritized improvements (recommendations only)

1. **Add category-specific evidence validation before emitting comparison evidence.** Keep restaurant filtering as-is, but require each selected review or extracted supporting span to substantiate the requested category. Retain multi-category evidence only when it independently supports each category. A generic substring match should not certify the whole merged result list.
2. **Replace or specialize the shared complaint probe.** Use category-specific positive/negative query wording, or retrieve category candidates once and classify/rerank within that category. Avoid appending the same generic complaint terms to all dimensions.
3. **Rerank and apply a calibrated relevance threshold.** Evaluate top-k and cutoffs using human-reviewed examples for both target restaurants and all four dimensions. When evidence fails the threshold, return an explicit insufficient-evidence result instead of filling the category with weak nearest neighbors.
4. **Make summaries and evidence counts category-specific.** Count and sentiment-partition only the validated dimension evidence; do not infer service quality from an overall review rating unless the review contains service-specific evidence.
5. **Add near-duplicate evidence handling without losing provenance.** Detect exact/near-identical normalized text across distinct source IDs for display or diversity control, while retaining every original review ID and reporting that multiple source records share similar wording.
6. **Add a candidate-backed comparison-service evaluation before integration.** Test the exact comparison path, including aspect queries, complaint probes, category gating, per-dimension evidence, retrieval mode, and empty/weak results. Use hand-reviewed relevance criteria; do not treat result count as a relevance score.
7. **Keep the embedding model unchanged for this work.** The current evidence points more directly to no category-aware filtering/reranking and broad query/merge behavior than to embedding compatibility.

## 6. Technical assessment and exact next phase

**Candidate soundness:** The recovery candidate is technically sound under Phase 2.6's persisted-count, vector-dimension, metadata, complete-ID parity, fresh-process reopen, and restaurant-isolation checks. It is **not yet fully relevance-validated** for category comparisons. This investigation found no evidence that rebuilding the candidate is necessary.

**Recommended next phase:** **Phase 2.6.2 — Candidate-only category evidence evaluation design and validation.** With separate explicit authorization, define a small human-reviewed query/evidence set for the two named restaurants and four dimensions, then test category-aware filtering/reranking and duplicate handling against the existing candidate in a read-only manner where technically safe. First document expected behavior and stop conditions. Do not integrate the candidate or start Phase 2.7 as part of that work; any implementation or runtime switch would need separate authorization.

## 7. Files inspected

- `src/rag/retriever.py`
- `src/rag/vector_store.py`
- `src/rag/embeddings.py`
- `src/rag/chunking.py`
- `src/comparison/comparison_service.py`
- `src/comparison/review_evidence.py`
- `src/guardrails/evidence.py`
- `src/api/routes.py`
- `tests/test_retriever.py`
- `tests/test_comparison.py`
- `docs/phase-2.6.1-retrieval-quality-investigation.md` (this report)
- Existing session report `phase-2.6-chromadb-recovery-candidate-checkpoint.md`

## 8. Preservation confirmation

This was a read-only investigation of the project and databases. The only file created was this requested report in the existing `docs/` directory; no existing source, test, frontend, API, configuration, dependency, dataset, or report file was modified. No ChromaDB database was opened, no retrieval query was rerun, and no indexing, repair, integration, or cleanup was performed. The recovery candidate and original main, backup, and staging databases remain as they were at the end of Phase 2.6.

**Stop point:** Phase 2.6.1 only. Phase 2.7 has not begun. Await separate authorization before any next phase or implementation.
