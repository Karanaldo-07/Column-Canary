from io import BytesIO
from pathlib import Path

import pytest

from app import create_app
from reconciliation import reconcile
from shipment_csv import CSVError, read_table


@pytest.mark.parametrize(
    ("pack", "count", "status", "suggestion"),
    [
        (12, 10, "matched", None),
        (1, 10, "matched", None),
        (12, 120, "suggested", 120),
        (12, 96, "unresolved", None),
        (12, 0, "unresolved", None),
        (None, 10, "unresolved", None),
        (12, None, "unresolved", None),
        (None, None, "unresolved", None),
    ],
)
def test_reconcile(pack, count, status, suggestion):
    catalog = {} if pack is None else {"A": pack}
    received = {} if count is None else {"A": count}
    row, = reconcile([("A", 10)], catalog, received)
    assert (row.status, row.suggested_units, row.counted) == (status, suggestion, count)


@pytest.mark.parametrize("role, column", [
    ("supplier", "qty"), ("catalog", "units_per_carton"), ("received", "received_units")
])
def test_duplicate_after_trimming(role, column):
    data = f"sku,{column}\nA,1\n A ,2\n".encode()
    with pytest.raises(CSVError, match=rf"{role}\.csv, record 3: Duplicate SKU A .*record 2"):
        read_table(data, role)


def session_form(client):
    client.get("/")
    with client.session_transaction() as session:
        return {"csrf": session["csrf"]}


def approval_form(review, csrf, sku=None):
    marker = b'name="shipment_id" value="'
    shipment_id = review.data.split(marker)[1].split(b'"')[0].decode()
    return {**csrf, "shipment_id": shipment_id, "sku": sku}


def upload_files(**overrides):
    inputs = {
        "supplier": b"sku,qty\nA,10\n",
        "catalog": b"sku,units_per_carton\nA,12\n",
        "received": b"sku,received_units\nA,10\n",
    }
    inputs.update(overrides)
    return {
        role: (BytesIO(data), f"{role}.csv")
        for role, data in inputs.items() if data is not None
    }


@pytest.fixture
def client(tmp_path):
    return create_app({"TESTING": True, "DATABASE": tmp_path / "test.db"}).test_client()


@pytest.mark.parametrize(("role", "data", "message"), [
    ("supplier", b"sku,qty\nA,1.5\n", b"record 2, qty"),
    ("supplier", b"sku,qty\nA,0\n", b"Enter a positive integer"),
    ("supplier", b"sku,qty\nA,ten\n", b"record 2, qty"),
    ("catalog", b"sku,units_per_carton\nA,0\n", b"record 2, units_per_carton"),
    ("received", b"sku,received_units\nA,-1\n", b"Enter a nonnegative integer"),
    ("supplier", b"sku,quantity\nA,10\n", b"Use the header sku,qty"),
    ("supplier", b'sku,qty\n"A,10\n', b"record 2: Check quoting and field length"),
    ("supplier", b'sku,qty\nA"B,10\n', b"Fix CSV quoting"),
    ("supplier", b"sku,qty\nA,10,extra\n", b"Supply exactly two fields"),
    ("supplier", b"sku,qty\n ,10\n", b"Supply a nonempty SKU"),
    ("supplier", b"sku,qty\n\xff,10\n", b"Save this file as UTF-8 CSV"),
    ("supplier", b"sku,qty\n", b"Add at least one supplier row"),
    ("supplier", b"sku,qty\nA,10\n A ,12\n", b"Duplicate SKU A"),
    ("catalog", b"sku,units_per_carton\nA,12\n A ,24\n", b"Duplicate SKU A"),
    ("received", b"sku,received_units\nA,10\n A ,20\n", b"Duplicate SKU A"),
    ("received", None, b"Choose one file"),
])
def test_invalid_upload_keeps_current_review(client, role, data, message):
    csrf = session_form(client)
    prior = client.post("/demo/carton-switch", data=csrf, follow_redirects=True)
    response = client.post("/upload", data={**csrf, **upload_files(**{role: data})})
    assert response.status_code == 400
    assert f"{role}.csv".encode() in response.data
    assert message in response.data
    assert client.get("/review").data == prior.data


@pytest.mark.parametrize(("changes", "evidence"), [
    ({"received": b"sku,received_units\nA,0\n"}, b"Counted 0 units."),
    ({"catalog": b"sku,units_per_carton\n"}, b"Missing catalog pack size."),
    ({"received": b"sku,received_units\n"}, b"Missing independent receiving count."),
    (
        {"catalog": b"sku,units_per_carton\n", "received": b"sku,received_units\n"},
        b"Missing catalog pack size and independent receiving count.",
    ),
])
def test_valid_discrepant_upload_cannot_export_or_approve(client, changes, evidence):
    csrf = session_form(client)
    review = client.post("/upload", data={**csrf, **upload_files(**changes)}, follow_redirects=True)
    assert review.status_code == 200 and evidence in review.data
    assert b"Manual review needed." in review.data
    form = approval_form(review, csrf, "A")
    assert client.post("/approve", data=form).status_code == 409
    assert client.post("/export", data=form).status_code == 409


def test_mixed_shipment_gate_and_export_values(client):
    csrf = session_form(client)
    for unresolved in (True, False):
        files = upload_files(
            supplier=b"sku,qty\nZ,10\nA,4\n" + (b"B,6\n" if unresolved else b""),
            catalog=b"sku,units_per_carton\nZ,12\nA,12\nB,12\n",
            received=b"sku,received_units\nZ,120\nA,4\nB,1\n",
        )
        review = client.post("/upload", data={**csrf, **files}, follow_redirects=True)
        form = approval_form(review, csrf, "Z")
        for invalid_sku in ("A", "unknown"):
            assert client.post("/approve", data={**form, "sku": invalid_sku}).status_code == 409
        assert client.post("/approve", data={**form, "csrf": "invalid"}).status_code == 400
        assert client.post("/export", data={**form, "approved": "true"}).status_code == 409
        for _ in range(2):
            assert client.post("/approve", data={**form, "normalized_units": 999}).status_code == 303
        exported = client.post("/export", data={**form, "normalized_units": 999})
        if unresolved:
            assert exported.status_code == 409 and exported.mimetype != "text/csv"
        else:
            assert exported.status_code == 200 and exported.mimetype == "text/csv"
            assert exported.data == b"sku,normalized_units\r\nZ,120\r\nA,4\r\n"


def test_request_size_limit(client):
    csrf = session_form(client)
    files = upload_files(supplier=b"x" * (4 * 1024 * 1024))
    response = client.post("/upload", data={**csrf, **files})
    assert response.status_code == 413
    assert b"4 MiB" in response.data


def test_review_guidance(client):
    empty = client.get("/review", follow_redirects=True)
    assert b"No active shipment" in empty.data
    csrf = session_form(client)
    pending = client.post("/demo/carton-switch", data=csrf, follow_redirects=True)
    assert b"Confirm the supplier reported cartons" in pending.data
    assert b'aria-describedby="conversion-1"' in pending.data
    assert b'id="conversion-1"' in pending.data
    short = client.post("/demo/short-shipment", data=csrf, follow_redirects=True)
    assert b"keep this row unresolved" in short.data


def test_upload_demo_approval_export_and_isolation(tmp_path):
    db = tmp_path / "shipments.db"
    app = create_app({"TESTING": True, "DATABASE": db})
    first, second = app.test_client(), app.test_client()
    first_form = session_form(first)
    second_form = session_form(second)
    shipment_field = b'name="shipment_id" value="'

    clean = Path(__file__).resolve().parents[1] / "samples" / "clean"
    files = {p.stem: (BytesIO(p.read_bytes()), p.name) for p in clean.glob("*.csv")}
    clean_review = first.post("/upload", data={**first_form, **files}, follow_redirects=True)
    assert b">Matched<" in clean_review.data
    clean_id = clean_review.data.split(shipment_field)[1].split(b'"')[0].decode()
    assert first.post("/export", data={**first_form, "shipment_id": clean_id}).data == (
        b"sku,normalized_units\r\nCANARY-001,120\r\n"
    )

    demo = first.post("/demo/carton-switch", data=first_form, follow_redirects=True)
    assert b"Approve 120 units" in demo.data
    shipment_id = demo.data.split(shipment_field)[1].split(b'"')[0].decode()
    first_form.update(shipment_id=shipment_id, sku="CANARY-001")
    second.post("/demo/carton-switch", data=second_form)
    assert second.post("/approve", data={**first_form, **second_form}).status_code == 409
    assert first.post("/export", data=first_form).status_code == 409
    assert first.post("/approve", data=first_form).status_code == 303
    export = first.post("/export", data=first_form)
    assert export.status_code == 200
    assert export.data == b"sku,normalized_units\r\nCANARY-001,120\r\n"
    assert b"Approve 120 units" in second.get("/review").data
    assert second.post("/export", data={**first_form, **second_form}).status_code == 409
    replacement = second.post(
        "/upload", data={**second_form, **upload_files()}, follow_redirects=True
    )
    assert b"CANARY-001" not in replacement.data
    assert second.post("/export", data=approval_form(replacement, second_form)).data == (
        b"sku,normalized_units\r\nA,10\r\n"
    )
    assert first.post("/export", data=first_form).data == export.data

    short = first.post("/demo/short-shipment", data=first_form, follow_redirects=True)
    assert b"Manual review needed." in short.data
    assert b"Counted 96 units." in short.data
    assert b"Approve 120 units" not in short.data
    assert b'type="submit" disabled>Export normalized CSV' in short.data
    assert first.post("/export", data=first_form).status_code == 409
    assert first.post("/approve", data=first_form).status_code == 409
    short_id = short.data.split(shipment_field)[1].split(b'"')[0].decode()
    short_form = {**first_form, "shipment_id": short_id}
    assert first.post("/approve", data=short_form).status_code == 409
    assert first.post("/export", data=short_form).status_code == 409


@pytest.mark.parametrize("scenario", ["carton-switch", "short-shipment"])
def test_demo_and_manual_upload_show_same_evidence(client, scenario):
    csrf = session_form(client)
    demo = client.post(f"/demo/{scenario}", data=csrf, follow_redirects=True)
    sample = Path(__file__).resolve().parents[1] / "samples" / scenario
    files = {path.stem: (BytesIO(path.read_bytes()), path.name) for path in sample.glob("*.csv")}
    manual = client.post("/upload", data={**csrf, **files}, follow_redirects=True)
    assert demo.status_code == manual.status_code == 200
    marker = b'name="shipment_id" value="'
    shipment_id = manual.data.split(marker)[1].split(b'"')[0]
    demo_id = demo.data.split(marker)[1].split(b'"')[0]
    demo_table = demo.data.split(b"<table>")[1].split(b"</table>")[0]
    manual_table = manual.data.split(b"<table>")[1].split(b"</table>")[0]
    assert demo_table.replace(demo_id, shipment_id) == manual_table
