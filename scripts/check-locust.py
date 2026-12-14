import csv
import math
import sys


def check(path):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    aggregate = next((row for row in rows if row["Name"] == "Aggregated"), None)
    if not aggregate or int(aggregate["Request Count"]) <= 0:
        raise ValueError("missing aggregate or no requests")
    total = int(aggregate["Request Count"])
    if int(aggregate["Failure Count"]) / total >= 0.01:
        raise ValueError("overall failure rate is at least 1%")
    measured = 0
    for row in rows:
        if row["Name"] == "Aggregated" or int(row["Request Count"]) == 0:
            continue
        method = row["Type"].upper()
        if method not in ("GET", "POST", "PATCH"):
            continue
        p95 = float(row["95%"])
        if not math.isfinite(p95) or p95 >= (500 if method == "GET" else 1000):
            raise ValueError(f"{method} {row['Name']} p95 exceeds its limit or is invalid")
        measured += 1
    if measured == 0:
        raise ValueError("no eligible endpoint timings")


if __name__ == "__main__":
    try:
        check(sys.argv[1])
    except (OSError, ValueError, KeyError, IndexError) as error:
        print(f"Locust evidence invalid: {error}", file=sys.stderr)
        sys.exit(1)
    print("Locust thresholds passed.")
