"""Loopback-only dashboard and JSON REST API."""

from importlib.resources import files
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request, url_for
from werkzeug.exceptions import HTTPException

from .drift import compare
from .ingest import InputError, parse_csv
from .store import ReportStore

REQUEST_LIMIT = 4 * 1024 * 1024


def create_app(database: Path | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=REQUEST_LIMIT, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
    )
    store = ReportStore(database or Path("instance/batchshift.sqlite3"))

    @app.after_request
    def set_headers(response: Response) -> Response:
        response.headers.update(
            {
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
            }
        )
        return response

    @app.errorhandler(InputError)
    def invalid_input(error: InputError) -> tuple[Response, int]:
        return jsonify(error=str(error)), 422

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException) -> tuple[Response, int]:
        return jsonify(error=error.description), error.code or 500

    @app.get("/")
    @app.get("/reports/<report_id>")
    def dashboard(report_id: str | None = None) -> str:
        history = store.recent()
        selected = report_id or (history[0]["id"] if history else None)
        report = store.get(selected) if selected else None
        if report_id and report is None:
            abort(404)
        return render_template("dashboard.html", history=history, report=report)

    @app.get("/api/reports")
    def recent_reports() -> Response:
        return jsonify(reports=store.recent())

    @app.get("/api/reports/<report_id>")
    def report_detail(report_id: str) -> Response:
        report = store.get(report_id)
        if report is None:
            abort(404)
        return jsonify(report)

    @app.post("/api/reports")
    @app.post("/api/demo")
    def create_report() -> Response:
        # JSON-only writes and no cross-origin grants keep browser requests same-origin.
        if request.mimetype != "application/json":
            abort(415, "Send an application/json object.")
        origin = request.headers.get("Origin")
        if origin and origin != request.host_url.rstrip("/"):
            abort(403, "Cross-origin writes are disabled.")
        try:
            payload = request.get_json()
        except RecursionError:
            abort(400, "JSON nesting is too deep.")
        if not isinstance(payload, dict):
            raise InputError("Provide a JSON object.")
        if request.path == "/api/demo":
            if payload:
                raise InputError("Send an empty object for the demo.")
            examples = files("batchshift").joinpath("examples")
            payload = {
                key: examples.joinpath(f"{key}.csv").read_text(encoding="utf-8")
                for key in ("reference", "current")
            }
            payload["title"] = "Last-mile delivery"
        if payload.keys() - {"reference", "current", "threshold", "title"}:
            raise InputError("Unknown report field.")
        title = payload.get("title", "Batch comparison")
        if (
            not isinstance(title, str)
            or not 1 <= len(title.strip()) <= 64
            or not title.isprintable()
        ):
            raise InputError("Use a printable report title of 1 to 64 characters.")
        result = compare(
            parse_csv(payload.get("reference")),
            parse_csv(payload.get("current")),
            payload.get("threshold", 0.2),
        )
        report = store.save(result, title.strip())
        app.logger.info(
            "Stored report %s with %d review flags", report["id"], report["alerts"]
        )
        response = jsonify(report)
        response.status_code = 201
        response.headers["Location"] = url_for("report_detail", report_id=report["id"])
        return response

    return app
