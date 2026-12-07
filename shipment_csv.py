import csv
import io
import re


COLUMNS = {"supplier": "qty", "catalog": "units_per_carton", "received": "received_units"}
# Validate quote placement as well as the CSV reader's structural checks.
FIELD = r'(?:[^",\r\n]*|"(?:""|[^"])*")'
RECORD = re.compile(rf'{FIELD},{FIELD}(?:\r\n|\r|\n)?')


class CSVError(ValueError):
    pass


def read_table(data, role):
    filename = f"{role}.csv"
    column = COLUMNS[role]
    try:
        source = io.StringIO(data.decode("utf-8-sig"), newline="")
    except UnicodeDecodeError as error:
        raise CSVError(f"{filename}: Save this file as UTF-8 CSV.") from error

    lines = source.readlines()
    reader = csv.reader(lines, strict=True)
    record = 1
    rows = {}
    first_seen = {}
    try:
        if next(reader, None) != ["sku", column]:
            raise CSVError(f"{filename}, record 1: Use the header sku,{column}.")
        start = reader.line_num
        record = 2
        for values in reader:
            raw = "".join(lines[start:reader.line_num])
            start = reader.line_num
            if len(values) != 2:
                raise CSVError(f"{filename}, record {record}: Supply exactly two fields.")
            if not RECORD.fullmatch(raw):
                raise CSVError(f"{filename}, record {record}: Fix CSV quoting.")
            sku, value = (field.strip() for field in values)
            location = f"{filename}, record {record}"
            if not sku or "\x00" in sku:
                raise CSVError(f"{location}, sku: Supply a nonempty SKU without NUL characters.")
            if sku in rows:
                raise CSVError(f"{location}: Duplicate SKU {sku} (first seen in record {first_seen[sku]}). Keep one row per SKU.")
            minimum = 0 if role == "received" else 1
            domain = "a nonnegative integer" if minimum == 0 else "a positive integer"
            if not re.fullmatch(r"[0-9]+", value):
                raise CSVError(f"{location}, {column}: Enter {domain}.")
            try:
                quantity = int(value.lstrip("0") or "0")
            except ValueError as error:
                raise CSVError(f"{location}, {column}: This integer is too long.") from error
            if quantity < minimum:
                raise CSVError(f"{location}, {column}: Enter {domain}.")
            rows[sku] = quantity
            first_seen[sku] = record
            record += 1
    except csv.Error as error:
        raise CSVError(f"{filename}, record {record}: Check quoting and field length.") from error
    if role == "supplier" and not rows:
        raise CSVError(f"{filename}: Add at least one supplier row.")
    return rows
