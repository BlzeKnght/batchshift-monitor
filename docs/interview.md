# Explaining BatchShift in an interview

## A 60-second introduction

“A delivery model learns from one mix of routes, parcels and service zones. When that mix changes, the team wants an early signal, even while actual delivery times are still coming in. BatchShift compares a reference CSV with a current CSV and produces one finding per feature. In the included delivery example, route lengths and regional shares change, and missing scan delays rise from 5% to 30%. I would inspect the data collection issue before drawing conclusions about the model. The dashboard and API make it easy to repeat the comparison and revisit previous findings.”

To demonstrate the distinction, run **Run delivery demo**, point to the small distribution distance on `scan_delay_min`, then point to its missing-rate jump. The populated observations can stay similar while most of the operational change happens in the missing records.

## Walk through one request

Trace `POST /api/reports` through `web.py`, `ingest.py`, `drift.py` and `store.py`. Flask validates the JSON contract. The parser converts each CSV to a dictionary of columns. The engine matches names, infers types from the baseline and returns typed dataclasses. The repository writes summary metadata and serialized findings in one transaction. The client receives a 201 response and can read the same report after a restart. This split lets the numerical tests run without a server or database.

## Twenty technical questions and answers

1. **What problem can you detect before labels arrive?** A change in the observed marginal distributions of the inputs. That warrants investigation. To say whether prediction quality changed, join predictions to actual outcomes and evaluate an appropriate metric.

2. **Why compare batches by column name?** Rows in the two batches represent independent observations. Names identify which variables are comparable, so column order and row order can vary. Missing or extra columns invalidate the comparison and produce a validation error.

3. **How does numeric type inference work?** The baseline sets the contract. Every populated baseline value must parse as a finite decimal for the column to be numeric. An incompatible current token creates a type-mismatch finding. A numeric identifier is a good example of why an explicit schema would help.

4. **How would you calculate KS distance on a whiteboard?** Sort the distinct values in both batches. At each value compute the fractions of each sample at or below it. For reference values [1, 1, 2] and current values [1, 2], the gap at 1 is |2/3 − 1/2| = 1/6. At 2 it is zero. The largest gap is 1/6.

5. **Why count ties before advancing the cumulative distribution?** All observations at a value belong to the same CDF step. Processing equal values in an arbitrary order across samples can create a temporary gap that neither empirical CDF has at that cutoff.

6. **How do you handle a previously unseen category?** Total variation iterates over the union of both category sets. An absent category has count zero. If a region rises from 0% to 40% while one existing region drops by 40 percentage points, half the sum of the two differences is 0.40.

7. **What does a threshold of 0.20 mean?** A feature is flagged if its distribution distance or absolute missing-rate change reaches 0.20. Numeric type mismatches are flagged separately. This is an analyst-selected effect-size threshold and should be calibrated against normal historical variation.

8. **Why measure missingness separately?** Blank fields have no measured numerical value or observed category. Imputing them would alter the distribution. Computing distance on populated data and reporting missing-rate change independently makes collection failures visible.

9. **How do you handle a completely empty column?** Its distance is unavailable. An empty reference gives unknown type. The missing-rate difference can still trigger review. If no rule triggers and a distance cannot be calculated, the result is marked insufficient.

10. **What is the algorithmic cost?** For a single populated column with n and m observations and u distinct combined values, histograms take O(n + m) time, with O(u log u) additional time to sort numeric support. Categorical comparison needs no sort. The parsed batches and working lists live in memory, with explicit limits on their size.

11. **Why use decimals and integer cross-products?** Decimal parsing preserves distinctions between large integer strings that binary floating-point can collapse. CDF gaps use count cross-products with a common denominator, converting to a floating-point effect size only for the final output.

12. **Why Flask and Waitress?** Flask provides routing, templating and request validation hooks with little ceremony. Waitress serves the WSGI app on Windows and Unix-like systems. The single-user, CPU-bound batch operation fits a synchronous request within the documented input limits.

13. **Why store both columns and a JSON payload in SQLite?** The history page needs only a few fields. A detail view needs a variable-length list of per-feature findings. Lightweight summary columns support the list, and JSON retrieves the whole immutable report in one query. Cross-report analytical queries would motivate a normalized findings table.

14. **What happens on simultaneous writes?** Each operation opens a separate connection and inserts a complete report in one transaction. SQLite serializes the writes. A test submits 24 requests through four workers and checks that all IDs are unique and all reports are present. Long-lived contention could still exceed SQLite's lock timeout.

15. **Is creating a report idempotent?** Each successful POST records a new run, so repeating a request creates another report. For a scheduler that retries after a lost response, add a client-supplied idempotency key with a unique constraint and a payload fingerprint.

16. **What protects the upload path?** The service binds to loopback, validates Host and browser Origin, accepts JSON writes, and enforces byte, row, column and cell limits. It processes CSV text in memory. Report titles and field names pass through escaped templates, and SQL uses bound parameters.

17. **Which information stays on disk?** Titles, feature names, timestamps, row counts, missing proportions, distances, flags and the threshold. The data-minimization test scans a reopened database for distinctive synthetic raw values. Feature names and titles can still contain sensitive information.

18. **How did you test across layers?** Unit tests use small distributions with hand-computable answers and malformed CSV cases. Integration tests check the HTTP contract, SQLite persistence, concurrency and security boundaries. A separate local browser run exercised a rejected upload, its correction, a successful comparison and the history link.

19. **When could a stable report be misleading?** Two inputs can keep identical marginal distributions while their correlation reverses. A seasonal mix can also mask a shift within one segment. Compare stratified slices or measure joint behaviour, then validate impact with labeled outcomes.

20. **What would you change for much larger data?** First measure parsing time, memory and lock contention on representative files. For larger inputs, stream categorical counts and use a documented approximate quantile summary for numeric features. Persist jobs and process them outside the HTTP request. Test approximation error against this exact implementation on manageable batches.

## Make a change you can defend

**Start with a prediction.** Copy the two files in `src/batchshift/examples/` to a temporary directory. In the current copy, change every `priority` to `standard`. Its reference mix is 20% express and 80% standard. Predict a TV distance of 0.20. Upload both files with the default threshold, then repeat at 0.21. Explain why the priority finding changes while the missing-rate finding remains.

**Add a feature-level threshold.** Work on a branch such as `feature/column-thresholds`. Write a failing test in `tests/test_drift.py` using two drifting features, one threshold override and one fallback. Add an optional mapping from feature name to threshold in `compare`, reject unknown feature names, and reuse the existing numeric bounds. Pass the resolved value into `compare_feature`. Record it per feature so a saved report remains interpretable. Extend `web.py` and the template. When displaying older payloads, fall back to the report-level value. Add API tests for a valid override and an invalid name.

**Verify the change independently.** Run pytest and both Ruff checks from the README. Restart the application against a disposable database, repeat the priority experiment and inspect the JSON. Open a report saved by the earlier version and verify its displayed threshold. Explain what changed, show the new test and identify one trade-off before adding the feature to your résumé.
