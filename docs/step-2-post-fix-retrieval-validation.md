# Step 2 — Post-Fix Retrieval Validation

**Verdict: PARTIAL PASS**  
**Integration readiness: Not ready**

## Scope and method

This validation exercised the updated comparison path against a disposable copy of
`data/chroma_db_recovery_candidate/`. The recovery candidate itself was not opened
through ChromaDB, modified, rebuilt, or integrated. The main, backup, and staging
databases were not accessed.

The test ran in the existing `.venv` with Python 3.14.6, ChromaDB 1.5.9, FastEmbed
0.9.1, and the cached `BAAI/bge-small-en-v1.5` model (384 dimensions). Offline model
loading was enabled. `ReviewRetriever` was created with `reviews_df=None`, so results
were vector-only; keyword fallback could not provide or disguise results. The
collection reopened in a fresh Python process and reported 182,484 vectors.

The comparison path requested up to 10 aspect-query results and up to 4
dimension-specific complaint-query results, filtered each review by dimension, then
deduplicated by review ID and normalized exact text. Relevance was assessed by
reading each final evidence item and checking whether its text actually supported
the requested dimension. Counts below are observations, not relevance scores.
`Relevant / weak` separates direct category evidence from mixed or ambiguous
evidence; no numerical score was assigned.

### Retrieval results

`Retrieved` is aspect-query hits + complaint-probe hits. `Filtered → final` shows
the count after category filtering and then after deduplication. Relevance is a
manual review of the final set.

| Restaurant / dimension | Retrieved | Filtered → final | Relevant / weak / unrelated | Duplicate handling and isolation | Representative retrieved evidence |
|---|---:|---:|---|---|---|
| Bengaluru Coffee House — Food | 6 + 0 | 5 → 5 | 5 / 0 / 0 | No repeated IDs in final set; one near-duplicate pair remains. Isolated. | `a946ae6e43e8b185`: “Taste of all of them is pretty good.” |
| Bengaluru Coffee House — Service | 6 + 0 | 1 → 1 | 1 / 0 / 0 | No duplicate; isolated. Only one review supports the category. | `a946ae6e43e8b185`: “Service here is usually fast.” |
| Bengaluru Coffee House — Ambience | 6 + 4 | 4 → 2 | 2 / 0 / 0 | Two cross-query duplicate entries were removed. The two remaining reviews are near-duplicates under different IDs. Isolated. | `55b0d4d30477eb6f`: “a bit crowded in the evenings” |
| Bengaluru Coffee House — Value | 6 + 4 | 5 → 3 | 3 / 0 / 0 | Two cross-query duplicate entries were removed. All final items discuss price; one is specifically a delivery-price experience. Isolated. | `014cfccd0bc60742`: “idlis at very cheap cost” |
| Mane Thindi — Food | 10 + 4 | 12 → 11 | 10 / 1 / 0 | One cross-query duplicate entry was removed. Isolated. One retained review is primarily an order/service complaint rather than food quality. | `1c08ede7371064d2`: “Food tastes good!” |
| Mane Thindi — Service | 10 + 4 | 11 → 8 | 8 / 0 / 0 | Three cross-query duplicate entries were removed. Isolated. | `067f215ab07a602c`: “Arrogant service.” |
| Mane Thindi — Ambience | 10 + 4 | 8 → 6 | 6 / 0 / 0 | Two cross-query duplicate entries were removed. Isolated. | `cfa7d1e59f463743`: “no seating place” and “crowded during weekend morning rush hour” |
| Mane Thindi — Value | 10 + 4 | 5 → 5 | 5 / 0 / 0 | No duplicate removed. Isolated. | `bb2ce28646533144`: “Cost is more Food qty not worth” |

Every final result set stayed within the requested restaurant, and the result
records had review IDs. The vector store also applies the requested restaurant ID
filter, while `ReviewRetriever` defensively checks the returned metadata.

### Category-filter observations and multi-aspect reviews

The filter substantially narrows the evidence and generally retains direct
category support. It is not a complete category classifier:

- **Confirmed Food false negative:** Mane Thindi review `6a11e8e7d5652f99` says
  “Food & Service is worst.” It was present in the raw results, retained for
  Service, and rejected for Food because the Food cue list does not recognize this
  explicit generic food complaint.
- **Confirmed Value false negatives:** Mane Thindi review `a5c6b65d48c7d182`
  says the jumbo tindi is “really good for what it costs”; it appeared in the raw
  results but was rejected for Value because the cue `cost` does not match `costs`.
  Review `16be7795147cd477`, which says “easy on the pocket pricing” and “don't
  to pay too much,” was also rejected for Value because those word forms are not
  in the exact cue list.
- **Ambience recall gap:** Mane Thindi review `1c08ede7371064d2` describes workers
  cleaning while customers eat. It was rejected for Ambience, although it can
  support a cleanliness/environment concern. Review `80f24c3e8a9f401b` explicitly
  says “ambience is not that good”; it appeared in Food results but not in the
  final Ambience set, indicating a retrieval-recall miss rather than a category
  filter decision.
- **Mixed Food evidence:** Mane Thindi review `73c9f315667d22b2` was accepted for
  both Food and Service. Its text mainly describes an omitted accompaniment and
  staff behavior, so its support for Food is weaker than its support for Service.
- **Multi-aspect evidence preserved:** Bengaluru Coffee House review
  `a946ae6e43e8b185` appears in Food, Service, and Value because it discusses
  dishes, service speed, and pricing. Mane Thindi review `b08d08b747626b84` appears
  in Food, Service, and Value because it discusses breakfast items, waiter
  service, and value for money. The filter therefore allows genuine multi-category
  support, but the misses above show that it does not preserve every such review.

### Duplicate evidence

The comparison path removed **0, 0, 2, 2, 1, 3, 2, and 0** duplicate candidate
entries respectively for the eight rows above. These are repeated retrieval
entries removed by review-ID or normalized-text deduplication; they do not
represent deleted or changed source records.

Deduplication does not remove all repetitive evidence. Bengaluru Coffee House
reviews `a7426b65a944d58d` and `55b0d4d30477eb6f` contain near-identical coffee,
masala-dosa, and evening-crowding wording, but have distinct IDs and differently
encoded text. Both remain in Food and Ambience. This is a repeated-evidence
limitation, not duplicate Chroma IDs.

## Before/after comparison

Phase 2.6 used direct vector-store queries with five results per category. This
validation used the actual comparison path, different aspect-query wording,
top-10 aspect retrieval, complaint probes, per-review category filtering, and
deduplication. The result counts are therefore **not directly comparable** and
should not be interpreted as a benchmark.

- **Bengaluru Coffee House — Food:** Phase 2.6 already showed relevant food
  evidence and repeated coffee/dosa wording. The post-fix final set has five
  directly relevant reviews, but the near-duplicate pair remains.
- **Bengaluru Coffee House — Service:** The Phase 2.6 top-five set was mixed and
  described as weak for dine-in service. The new comparison path retains one
  review with an explicit service statement, improving precision but leaving
  sparse evidence. Reading its complete source review also revealed that it
  discusses service; the Phase 2.6 excerpt had not shown that sentence.
- **Bengaluru Coffee House — Ambience:** Phase 2.6 was mixed. The new final set
  contains two relevant evening-crowding reviews, but both are near-duplicates
  and do not provide diverse seating/decor evidence.
- **Bengaluru Coffee House — Value:** Phase 2.6 had some direct price evidence
  mixed with other topics. The new three-item set is price-specific, including
  one delivery-price experience.
- **Mane Thindi — Food:** Phase 2.6 had relevant food reviews. The new set
  retains many relevant items but includes one weak service/order-focused review
  and rejects an explicit “Food & Service” complaint from the Food category.
- **Mane Thindi — Service:** Phase 2.6 had both positive and negative service
  evidence. The new set has eight category-supported reviews; this is a
  precision improvement, though the text discrepancy below requires attention.
- **Mane Thindi — Ambience:** Phase 2.6 included seating and crowding evidence.
  The new set has six direct ambience items, but misses a returned cleanliness
  concern and does not retrieve a review that explicitly criticizes ambience.
- **Mane Thindi — Value:** Phase 2.6 included price/value evidence. The new final
  set has five relevant items, but two additional value-supporting reviews were
  retrieved and rejected by cue wording.

## Diff and change-scope verification

The read-only working-tree/diff inspection found the six authorized Step 1 files
with their implementation changes:

- `src/rag/retriever.py`
- `src/comparison/comparison_service.py`
- `src/guardrails/evidence.py`
- `tests/test_retriever.py`
- `tests/test_comparison.py`
- `tests/test_guardrails.py`

It also showed the previously authorized Phase 1 changes in
`src/api/routes.py`, `tests/test_api.py`, and `tests/test_e2e_real_data.py`.
Those are prior work, not new Step 2 edits. No unexpected frontend,
configuration, dependency, or environment changes were identified. No source or
test file was edited during this validation. No tests were run because this was a
read-only retrieval validation, not a code-change task.

## Environment, preservation, and limitations

- The candidate copy was created at
  `C:\Users\NITHIN B C\AppData\Local\Temp\comparebite-step2-candidate-copy-d0efccdc53ec45c989068f0912699a9c`.
  It was SHA-256 verified byte-for-byte against the candidate before testing.
- After ChromaDB opened and queried the copy, its `chroma.sqlite3` hash was
  `B29C8ED578012FA9CAFA7C25B24BF9F76973980A9DCF093B91F1AB12E0A206E9`. The
  candidate's corresponding file hash was
  `F7F82FDA38A95B3A7E02D80B670219957B1127BF8D8284F612B618100576DD15`; the
  five HNSW files had matching hashes between the candidate and copy. The
  candidate directory itself was not opened through ChromaDB. The copy remains
  in place and was not cleaned up.
- An earlier wildcard-copy attempt left this empty directory in place:
  `C:\Users\NITHIN B C\AppData\Local\Temp\comparebite-step2-candidate-copy-9460a4c6492a4b09a62328528ef37290`.
  It was not removed.
- The current SHA-256 of
  `data/processed/structured_reviews.parquet` is
  `A31DD79AC21F01C0C0089CEF951BD0C7D9005062862AE3CF295CBC5036AE1B92`, matching
  the Phase 2.6 checkpoint. The file was read only.
- A text discrepancy was observed for `a946ae6e43e8b185` and other service
  reviews: the retrieved candidate text renders “forst service,” while the
  corresponding current Parquet source text says “fast service.” No source text
  was altered during this validation. The reason for this candidate/source text
  discrepancy is unknown and should be investigated before integration.
- The main, backup, and staging ChromaDB directories were not opened or modified
  during this validation. Phase 2.6's checkpoint records matching protected
  directory manifests for its own pre/post verification.
- No dependencies, models, source code, tests, frontend, API configuration, or
  project databases were changed. The disposable copy's SQLite file changed
  during ChromaDB access, as documented above. No deployment or remote Git
  operation was performed.

One supplemental evidence-capture attempt initially used an incompatible
instrumentation function signature and returned incomplete aspect-query
telemetry; that output was discarded. After correcting the harness, all eight
counts matched the original validation output. No project error was found. The
valid retrieval runs reported no runtime errors or warnings.

## Final assessment and next step

The candidate remains structurally usable for further isolated evaluation:
182,484 vectors reopen, the requested restaurant isolation holds, and category
filtering improves precision for most displayed result sets. However, relevance
recall is incomplete, some retained evidence is mixed, near-duplicate evidence
remains, and a candidate/source text discrepancy needs explanation.

**Integration is not recommended yet.** The next step is to review this
PARTIAL PASS and, only with separate authorization, address the demonstrated
category-cue false negatives and candidate/source text discrepancy, then repeat
the targeted candidate-copy validation. Do not integrate the candidate or begin
Step 3 as part of this report.
