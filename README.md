# BatchShift Monitor

Compare two CSV snapshots of model inputs and see which features changed, how far they moved and which findings warrant investigation. BatchShift runs locally, exposes the same comparison engine through a dashboard and a JSON API, and saves aggregate reports in SQLite.

![BatchShift delivery report showing three flagged features and their distribution and missing-rate measurements](docs/dashboard.png)

## Why monitor inputs?

A delivery-time estimator trained on short, central-city routes can encounter a very different workload when a carrier expands into the suburbs. Accuracy labels may take days to arrive. An analyst can compare a known reference period with incoming records today, then investigate route mix, collection failures or changes in upstream systems. Feature monitoring is also used in managed ML platforms. [Google Cloud feature monitoring](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/featurestore/latest/monitor-features)

## Try the delivery demo

Requires Python 3.11 or newer and Git. From a terminal, clone the repository and create a virtual environment.

```sh
git clone https://github.com/BlzeKnght/batchshift-monitor.git
cd batchshift-monitor
python -m venv .venv
```

Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS/Linux. Install and start the service.

```sh
python -m pip install ".[dev]"
python -m batchshift
```

Open [the local dashboard](http://127.0.0.1:8765) and click **Run delivery demo**. The packaged synthetic data contains 160 reference rows and 120 current rows. At the default threshold of 0.20, three of five features warrant review.

| Feature | Evidence | Investigation |
| --- | --- | --- |
| `route_km` | Numeric distance 0.400 | Check the distribution of route lengths after coverage expansion. |
| `service_zone` | Categorical distance 0.400 | Check whether the regional mix reflects a business change. |
| `scan_delay_min` | Missing rate rises from 5% to 30% | Inspect scan collection before interpreting delay measurements. |

Parcel weight and delivery priority remain stable in this example. Click **View JSON** to inspect full-precision findings. Each run has a permanent local URL while its database exists. Recent comparisons lists the last 20 writes.

## Compare your own data

1. Choose **New comparison**. Select a baseline CSV and a current CSV with the same column names. Column and row order can differ.
2. Give the report a short title and set a threshold in `(0, 1]`. A distance or absolute missing-rate change equal to the threshold triggers review.
3. Read the **Finding** column. A numeric type mismatch also triggers review. **Insufficient** means one or both batches have no usable values and no other rule raised a flag.

Use UTF-8, a comma delimiter and a header. A UTF-8 BOM and quoted commas are supported. Empty or whitespace-only cells count as missing. Blank physical records are skipped. Quote an empty field as `""` to represent a missing value in a single-column file. The parser trims surrounding whitespace and rejects duplicate headers, ragged rows and malformed quoting. Limits per CSV are 1 MiB, 10,000 rows, 64 columns and 256 characters per cell. The serialized HTTP request also has a 4 MiB limit.

## How the scores work

| Signal | Calculation | Interpretation |
| --- | --- | --- |
| Numeric distribution | Two-sample Kolmogorov–Smirnov distance, the largest vertical gap between empirical cumulative distribution functions | 0.4 means that at some cutoff the fractions at or below that value differ by 40 percentage points. |
| Category distribution | Total variation distance, half the sum of absolute frequency-share differences across the union of categories | 0.4 corresponds to reallocating 40% of probability mass to match the other distribution. |
| Completeness | Absolute difference in missing proportions, measured across all rows | A rise from 5% to 30% gives a 0.25 gap. |

Type inference uses the reference batch. A populated column is numeric when every nonempty reference value parses as a finite decimal. One incompatible current value in a numeric feature triggers review and suppresses that feature's distance. Distribution scores use only populated values. An entirely empty reference column has unknown type. Scores are effect sizes. Their operational importance depends on sample size, seasonality and the model's use of the feature.

## Architecture

```mermaid
flowchart LR
    B[Browser dashboard] --> W[Flask routes on Waitress]
    A[JSON API client] --> W
    W --> I[Bounded CSV parser]
    I --> D[Pure Python drift engine]
    D --> S[ReportStore]
    S --> Q[(SQLite summaries)]
    Q --> S
    S --> W
```

Each POST validates the request, aligns the batches by column name, computes findings and commits one report. Each database operation owns its connection. The history query reads lightweight report metadata, and a detail query decodes one JSON payload. Standard-library counters, decimal numbers and integer count differences handle ties and avoid binning assumptions. The frontend uses Jinja, CSS and a small JavaScript file for uploading and submitting comparisons.

## REST API

| Method | Path | Result |
| --- | --- | --- |
| POST | `/api/reports` | Submit JSON with CSV strings `reference` and `current`. Optional `title` and numeric `threshold`. Returns 201, the report body and a Location header. |
| POST | `/api/demo` | Send `{}` to compare the bundled CSVs and save the result. |
| GET | `/api/reports` | Up to 20 summaries, newest first. |
| GET | `/api/reports/{id}` | Full saved report, including per-feature distances, reasons and missing rates. |

With the server running, this example works in a Python shell and requires only the standard library.

```python
import json
from urllib.request import Request, urlopen

payload = {
    "title": "Fulfilment mix",
    "reference": "zone,minutes\ncentral,12\ncentral,14\n",
    "current": "zone,minutes\neast,21\neast,23\n",
    "threshold": 0.2,
}
request = Request(
    "http://127.0.0.1:8765/api/reports",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
with urlopen(request, timeout=10) as response:
    print(json.load(response)["alerts"])  # 2
```

Invalid CSV, schema, title or threshold returns 422. Malformed JSON returns 400, an unsupported content type returns 415 and a missing report returns 404. At the HTTP body limit the server can reject a request with 413 before Flask handles it.

## Local operation and security

- Waitress binds to loopback. Host validation, JSON-only writes, same-origin browser checks, output escaping and a restrictive content security policy protect the local web interface.
- The application persists report titles, feature names, aggregate statistics and timestamps. Input rows and category labels are excluded from reports. Use neutral titles and column names for sensitive work.
- The default database is `instance/batchshift.sqlite3` under the working directory. To select another file or port, run `python -m batchshift --database data/reports.sqlite3 --port 8080`.
- Logging includes report identifiers and flag counts. SQL uses bound parameters. Database files, virtual environments and local environment files are ignored by Git.
- Operate on a trusted workstation. Local processes with access to the port can create and read reports. The service has no user accounts, encryption at rest or automatic retention. To remove stored history, stop the service and remove its database.

## Testing

```sh
python -m pip install ".[dev]"
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

Pytest covers hand-computable distances, missing values, numeric precision, schema and request boundaries, persistence after reopening, concurrent writes, escaped rendering and the compiled demo report. GitHub Actions runs lint, formatting and tests on Python 3.11–3.14. To audit the installed third-party packages separately, install `pip-audit` and run `python -m pip_audit --local --skip-editable`.

## Project structure

```text
src/batchshift/
  __main__.py       loopback service entry point
  ingest.py         CSV limits, validation and column storage
  drift.py          feature inference, distances and flagging rules
  store.py          SQLite report repository
  web.py            application factory, API and dashboard routes
  examples/         two synthetic delivery snapshots
  templates/        server-rendered dashboard
  static/           styles and file submission
tests/              unit and integration tests
docs/               screenshot, interview guide and portfolio material
.github/workflows/  CI matrix
```

## Limitations and next steps

- These univariate comparisons can miss changing relationships between features. Measuring accuracy or concept drift requires predictions and observed outcomes.
- Small batches can produce large distances by chance. Calibrate the threshold against historical comparable periods. Per-feature thresholds and minimum sample sizes would improve triage.
- Numeric-looking IDs and mixed-type reference columns can be misclassified. An explicit column schema would let analysts override inference.
- The bounded in-memory design suits analyst-sized snapshots. Larger workloads would need streaming ingestion and a different numeric summary strategy. SQLite retains all reports until the owner removes the database.

The [interview and extension guide](docs/interview.md) walks through the algorithms, design decisions and a first independent change. The [portfolio notes](docs/portfolio.md) contain résumé copy and repository metadata. Released under the [MIT License](LICENSE).
