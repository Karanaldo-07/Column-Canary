import csv
import io
import json
import os
import secrets
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.parse import quote, unquote

from flask import Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for

from reconciliation import normalized_rows, reconcile
from shipment_csv import COLUMNS, CSVError, read_table


SAMPLES = {"carton-switch": "Carton switch", "short-shipment": "Short shipment"}


@contextmanager
def transaction(db_path, *, write=False):
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("COLUMN_CANARY_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=str(Path(app.instance_path) / "shipments.sqlite3"),
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})
    app.add_template_filter(lambda value: quote(value, safe=""), "sku_token")
    db_path = app.config["DATABASE"]
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with transaction(db_path, write=True) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS shipments (
                id TEXT PRIMARY KEY, owner TEXT UNIQUE NOT NULL,
                label TEXT NOT NULL, inputs TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS approvals (
                shipment_id TEXT REFERENCES shipments(id) ON DELETE CASCADE,
                sku TEXT NOT NULL, units TEXT NOT NULL,
                PRIMARY KEY (shipment_id, sku)
            )
        """)

    @app.before_request
    def identify_session():
        if "owner" not in session:
            session["owner"] = secrets.token_urlsafe(24)
            session["csrf"] = secrets.token_urlsafe(24)
        g.owner = session["owner"]
        if request.method == "POST":
            token = request.form.get("csrf", "")
            if not secrets.compare_digest(token.encode(), session["csrf"].encode()):
                abort(400, "This form has expired. Open the current review or start a shipment from the upload page.")

    def save_shipment(inputs, label):
        with transaction(db_path, write=True) as db:
            db.execute("DELETE FROM shipments WHERE owner = ?", (g.owner,))
            db.execute(
                "INSERT INTO shipments VALUES (?, ?, ?, ?)",
                (secrets.token_urlsafe(24), g.owner, label, json.dumps(inputs)),
            )
        return redirect(url_for("review"), code=303)

    def load_shipment(db, *, require_form_id=False):
        shipment = db.execute(
            "SELECT id, label, inputs FROM shipments WHERE owner = ?", (g.owner,)
        ).fetchone()
        if require_form_id and (shipment is None or request.form.get("shipment_id") != shipment[0]):
            abort(409, "This shipment is no longer active. Open the current review.")
        return shipment

    def evaluate(db, shipment):
        inputs = json.loads(shipment[2])
        results = reconcile(inputs["supplier"].items(), inputs["catalog"], inputs["received"])
        recorded = dict(db.execute(
            "SELECT sku, units FROM approvals WHERE shipment_id = ?", (shipment[0],)
        ))
        approvals = {
            row.sku: row.suggested_units for row in results
            if row.status == "suggested" and recorded.get(row.sku) == str(row.suggested_units)
        }
        return results, approvals

    @app.get("/")
    def index():
        return render_template("index.html", samples=SAMPLES, columns=COLUMNS)

    @app.post("/upload")
    def upload():
        inputs = {}
        for role in COLUMNS:
            files = request.files.getlist(role)
            if len(files) != 1 or not files[0].filename:
                abort(400, f"Choose one file for {role}.csv.")
            inputs[role] = read_table(files[0].read(), role)
        return save_shipment(inputs, "Uploaded shipment")

    @app.post("/demo/<scenario>")
    def demo(scenario):
        if scenario not in SAMPLES:
            abort(404)
        directory = Path(app.root_path) / "samples" / scenario
        inputs = {
            role: read_table((directory / f"{role}.csv").read_bytes(), role)
            for role in COLUMNS
        }
        return save_shipment(inputs, SAMPLES[scenario])

    @app.get("/review")
    def review():
        with transaction(db_path) as db:
            shipment = load_shipment(db)
            if shipment is None:
                flash("No active shipment. Choose a sample below or upload the three CSV files.")
                return redirect(url_for("index"))
            results, approvals = evaluate(db, shipment)
        return render_template(
            "review.html", shipment_id=shipment[0], label=shipment[1], results=results,
            approvals=approvals, can_export=normalized_rows(results, approvals) is not None,
            samples=SAMPLES,
        )

    @app.post("/approve")
    def approve():
        with transaction(db_path, write=True) as db:
            shipment = load_shipment(db, require_form_id=True)
            results, _ = evaluate(db, shipment)
            sku = unquote(request.form.get("sku", ""))
            row = next((row for row in results if row.sku == sku), None)
            if row is None or row.status != "suggested":
                abort(409, "This SKU has no conversion available for approval.")
            db.execute(
                "INSERT OR REPLACE INTO approvals VALUES (?, ?, ?)",
                (shipment[0], sku, str(row.suggested_units)),
            )
        return redirect(url_for("review"), code=303)

    @app.post("/export")
    def export():
        with transaction(db_path) as db:
            shipment = load_shipment(db, require_form_id=True)
            results, approvals = evaluate(db, shipment)
            rows = normalized_rows(results, approvals)
            if rows is None:
                abort(409, "Resolve all discrepancies and approve pending conversions before exporting.")
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(("sku", "normalized_units"))
        writer.writerows(rows)
        return Response(
            output.getvalue(), mimetype="text/csv",
            headers={"Content-Disposition": 'attachment; filename="normalized.csv"'},
        )

    @app.errorhandler(CSVError)
    def csv_error(error):
        return render_template("error.html", message=str(error)), 400

    @app.errorhandler(400)
    @app.errorhandler(409)
    @app.errorhandler(413)
    def request_error(error):
        message = error.description
        if error.code == 413:
            message = "Submit a smaller shipment. The three files and form data must fit within 4 MiB."
        return render_template("error.html", message=message), error.code

    return app
