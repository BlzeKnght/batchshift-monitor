# Portfolio material

## Résumé title

**BatchShift Monitor | Python Feature Drift Monitoring**

## Short description

Local-first application for comparing reference and incoming ML feature batches. A browser dashboard and REST API surface changes in numerical distributions, category mix and missing-data rates.

## Résumé bullets

- Implemented two-sample Kolmogorov–Smirnov and total variation distances for tabular model inputs, detecting three review-worthy changes across five features in a synthetic delivery dataset.
- Built a Flask REST API and responsive dashboard backed by transactional SQLite storage, allowing analysts to upload CSVs and revisit reports while retaining only feature-level summaries and report metadata.
- Developed a pytest suite covering statistical edge cases, invalid uploads, persistence and concurrent report creation, and configured a four-version Python test matrix in GitHub Actions.

## Why it belongs in a portfolio

For a software engineering interview, demonstrate how one report travels from HTTP request to a database transaction, and how separate connections behave under concurrent writes. For an AI interview, derive a distance on paper and explain why feature drift alone cannot establish an accuracy loss. For a security-focused interview, demonstrate bounded ingestion, same-origin write checks and the test for raw-value retention.

Python, SQL, Git and REST APIs all appear in U.S. software developer job-posting data. The repository provides concrete work samples for each. [O*NET technology demand for software developers](https://www.onetonline.org/link/demand/15-1252.00)

## Technical skills demonstrated

Python · type hints and dataclasses · empirical distributions · KS distance · total variation distance · missing-data analysis · bounded CSV parsing · Flask · REST API design · Waitress · SQLite and SQL transactions · HTML/CSS/JavaScript · pytest · Ruff · GitHub Actions · defensive input validation

## GitHub repository description

Local-first Python feature drift monitor with numerical and categorical comparisons, a Flask dashboard, a JSON REST API and SQLite report history.

## Repository topics

`python` · `machine-learning` · `mlops` · `data-drift` · `model-monitoring` · `data-quality` · `flask` · `sqlite` · `pytest` · `github-actions`

Use the demo results as evidence from synthetic data. Describe your own contributions and any AI assistance accurately. Complete the independent change in the [interview guide](interview.md) to add an example you can personally defend.
