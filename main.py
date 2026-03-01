import os
import sqlite3

from extract import extract

DB_PATH = os.path.join(os.path.dirname(__file__), "hydrology.db")


def create_schema(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS stations (
            station_id TEXT PRIMARY KEY,
            station_name TEXT,
            river_name TEXT,
            latitude REAL,
            longitude REAL
        );
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS measurements (
            measurement_id INTEGER PRIMARY KEY AUTOINCREMENT,
            station_id TEXT NOT NULL,
            parameter TEXT NOT NULL,
            unit TEXT NOT NULL,
            datetime TEXT NOT NULL,
            value REAL,
            quality TEXT,
            measure_id TEXT,
            FOREIGN KEY (station_id) REFERENCES stations(station_id)
        );
    """)

    # Prevent duplicates on reruns (idempotent loads)
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_measurement
        ON measurements (station_id, parameter, unit, datetime);
    """)

    conn.commit()


def transform(payload: dict) -> tuple[dict, list[dict]]:
    station = payload["station"]
    rows: list[dict] = []

    for series in payload["series"]:
        for item in series["items"]:
            dt = item.get("dateTime")
            if not dt:
                continue

            rows.append({
                "station_id": station["station_id"],
                "parameter": series["parameter"],
                "unit": series["unit"],
                "datetime": dt,
                "value": item.get("value"),
                "quality": item.get("quality"),
                "measure_id": series["measure_id"],
            })

    return station, rows


def load(conn: sqlite3.Connection, station: dict, rows: list[dict]) -> None:
    conn.execute("""
        INSERT OR IGNORE INTO stations (station_id, station_name, river_name, latitude, longitude)
        VALUES (?, ?, ?, ?, ?);
    """, (
        station["station_id"],
        station["station_name"],
        station["river_name"],
        station["latitude"],
        station["longitude"],
    ))

    inserted = 0
    for r in rows:
        cur = conn.execute("""
            INSERT OR IGNORE INTO measurements
            (station_id, parameter, unit, datetime, value, quality, measure_id)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (
            r["station_id"],
            r["parameter"],
            r["unit"],
            r["datetime"],
            r["value"],
            r["quality"],
            r["measure_id"],
        ))
        inserted += cur.rowcount

    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM measurements;").fetchone()[0]
    print("Rows prepared:", len(rows))
    print("Inserted new rows:", inserted)
    print("Total rows in measurements:", total)


def main() -> None:
    print("Using DB at:", DB_PATH)

    payload = extract(limit=10)
    print("Series counts:", [len(s["items"]) for s in payload["series"]])

    station, rows = transform(payload)

    with sqlite3.connect(DB_PATH) as conn:
        create_schema(conn)
        load(conn, station, rows)

    print(f"Done. DB written to {DB_PATH}")


if __name__ == "__main__":
    main()