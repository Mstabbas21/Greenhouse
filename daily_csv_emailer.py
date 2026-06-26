from __future__ import annotations

import csv
import os
import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

from influxdb_client import InfluxDBClient

SECONDS_24_HOURS = 24 * 60 * 60
BEIRUT_TZ = ZoneInfo("Asia/Beirut")

EXPORT_DIR = Path(os.getenv("EXPORT_DIR", "daily_exports"))
EMAIL_SUBJECT = os.getenv("EMAIL_SUBJECT", "Daily InfluxDB CSV report")
SEND_IMMEDIATELY = os.getenv("SEND_IMMEDIATELY", "1") == "1"
RUN_FOREVER = os.getenv("RUN_FOREVER", "0") == "1"

# Window used to align timestamps from different sensors (1m, 5m, 30s, ...)
ALIGN_WINDOW = os.getenv("ALIGN_WINDOW", "1m")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_TO = os.getenv("EMAIL_TO", "")

INFLUX_URL = os.getenv("INFLUX_URL", "")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "")
INFLUX_ORG = os.getenv("INFLUX_ORG", "")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "")

# -------------------------------------------------------------------
# All measurements + their fields.
# "has_station": True  -> pivot on ["_time", "station"]
# "has_station": False -> pivot on ["_time"] only (e.g. weather station)
# -------------------------------------------------------------------
MEASUREMENTS = {
    "weather_metrics": {
        "has_station": False,
        "fields": [
            "weather_humidity",
            "weather_noise",
            "weather_pm10",
            "weather_pm25",
            "weather_pressure",
            "weather_temperature",
            "weather_wind_direction",
            "weather_wind_speed",
        ],
    },
    "environment_metrics": {
        "has_station": True,
        "fields": [
            "temperature_air",
            "humidity_air",
            "indoor temperature",
            "indoor humidity",
            "oxygen_concentration",
            "CO2",
        ],
    },
    "water_quality_metrics": {
        "has_station": True,
        "fields": [
            "water_temperature",
            "water_quality_temperature",
            "pH",
            "EC",
            "TDS",
            "salinity",
            "dissolved_oxygen",
            "DO_main",
            "turbidity",
            "ORP",
        ],
    },
    "soil_metrics": {
        "has_station": True,
        "fields": [
            "soil_temperature",
            "soil_moisture",
            "soil_pH",
            "soil_conductivity",
            "nitrogen",
            "phosphorus",
            "potassium",
        ],
    },
    "radiation_metrics": {
        "has_station": True,
        "fields": [
            "irradiation",
            "uv_index",
        ],
    },
}

# Final CSV column order: time + station first, then every field
ALL_FIELDS: list[str] = []
for _m in MEASUREMENTS.values():
    ALL_FIELDS.extend(_m["fields"])

COLUMNS = ["time", "station"] + ALL_FIELDS


def require_env():
    missing = []
    for name, value in {
        "SMTP_HOST": SMTP_HOST,
        "SMTP_USER": SMTP_USER,
        "SMTP_PASSWORD": SMTP_PASSWORD,
        "EMAIL_TO": EMAIL_TO,
        "INFLUX_URL": INFLUX_URL,
        "INFLUX_TOKEN": INFLUX_TOKEN,
        "INFLUX_ORG": INFLUX_ORG,
        "INFLUX_BUCKET": INFLUX_BUCKET,
    }.items():
        if not value:
            missing.append(name)

    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))


def today_range_utc():
    """Today's window in Beirut time (midnight Beirut -> now), expressed in UTC for Flux."""
    now_beirut = datetime.now(BEIRUT_TZ)

    start_beirut = datetime(
        now_beirut.year,
        now_beirut.month,
        now_beirut.day,
        0,
        0,
        0,
        tzinfo=BEIRUT_TZ,
    )

    start_utc = start_beirut.astimezone(timezone.utc)
    stop_utc = now_beirut.astimezone(timezone.utc)

    return (
        start_utc.isoformat().replace("+00:00", "Z"),
        stop_utc.isoformat().replace("+00:00", "Z"),
    )


def build_query(measurement: str, fields: list[str], has_station: bool, start: str, stop: str) -> str:
    field_filter = " or\n    ".join(f'r._field == "{f}"' for f in fields)
    row_key = '["_time", "station"]' if has_station else '["_time"]'

    return f'''
from(bucket: "{INFLUX_BUCKET}")
  |> range(start: time(v: "{start}"), stop: time(v: "{stop}"))
  |> filter(fn: (r) => r._measurement == "{measurement}")
  |> filter(fn: (r) =>
    {field_filter}
  )
  |> aggregateWindow(every: {ALIGN_WINDOW}, fn: last, createEmpty: false)
  |> pivot(rowKey:{row_key}, columnKey: ["_field"], valueColumn: "_value")
  |> sort(columns: ["_time"])
'''


def export_influx_to_csv() -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    start, stop = today_range_utc()
    filename_date = datetime.now(BEIRUT_TZ).strftime("%Y%m%d")
    csv_path = EXPORT_DIR / f"sensor_readings_{filename_date}.csv"

    # merged[(time_iso, station)] -> {field: value}
    merged: dict[tuple[str, str], dict[str, object]] = {}

    with InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG, timeout=60_000) as client:
        query_api = client.query_api()

        for measurement, cfg in MEASUREMENTS.items():
            query = build_query(measurement, cfg["fields"], cfg["has_station"], start, stop)
            tables = query_api.query(query, org=INFLUX_ORG)

            for table in tables:
                for record in table.records:
                    time_beirut = record.get_time().astimezone(BEIRUT_TZ).isoformat()

                    station = record.values.get("station")
                    if station is None or station == "":
                        station = "1"  # default for the weather station
                    station = str(station)

                    key = (time_beirut, station)
                    if key not in merged:
                        merged[key] = {}

                    for field in cfg["fields"]:
                        value = record.values.get(field)
                        if value is not None:
                            merged[key][field] = value

    # Sort rows by time, then station
    sorted_keys = sorted(merged.keys(), key=lambda k: (k[0], k[1]))

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)

        for time_beirut, station in sorted_keys:
            values = merged[(time_beirut, station)]
            row = [time_beirut, station] + [values.get(field, "") for field in ALL_FIELDS]
            writer.writerow(row)

    print(f"Rows exported: {len(sorted_keys)}")
    return csv_path


def send_email_with_attachment(csv_path: Path):
    msg = EmailMessage()
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL_TO
    msg["Subject"] = EMAIL_SUBJECT
    msg.set_content("Hello,\n\nAttached is today's CSV export from InfluxDB Cloud.\n")

    msg.add_attachment(
        csv_path.read_bytes(),
        maintype="text",
        subtype="csv",
        filename=csv_path.name,
    )

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.starttls()
        smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.send_message(msg)


def run_once():
    csv_path = export_influx_to_csv()
    print(f"CSV created: {csv_path}")

    try:
        send_email_with_attachment(csv_path)
        print("Email sent successfully.")
    except Exception:
        print(f"Email failed. CSV kept here: {csv_path}")
        raise
    else:
        csv_path.unlink(missing_ok=True)
        print(f"CSV deleted: {csv_path}")


SEND_HOUR = int(os.getenv("SEND_HOUR", "23"))
SEND_MINUTE = int(os.getenv("SEND_MINUTE", "59"))


def seconds_until_next_send() -> float:
    """Return seconds until the next SEND_HOUR:SEND_MINUTE in Beirut time."""
    from datetime import timedelta
    now = datetime.now(BEIRUT_TZ)
    target = now.replace(hour=SEND_HOUR, minute=SEND_MINUTE, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def main():
    require_env()

    if SEND_IMMEDIATELY:
        print(f"[{datetime.now(BEIRUT_TZ).isoformat()}] Running immediately...")
        try:
            run_once()
        except Exception as exc:
            print(f"Immediate run failed: {exc}")

    if not RUN_FOREVER:
        return

    print(f"Scheduler started — will send daily at {SEND_HOUR:02d}:{SEND_MINUTE:02d} Beirut time.")

    while True:
        from datetime import timedelta
        wait = seconds_until_next_send()
        now = datetime.now(BEIRUT_TZ)
        next_run = now.replace(hour=SEND_HOUR, minute=SEND_MINUTE, second=0, microsecond=0)
        if next_run <= now:
            next_run += timedelta(days=1)
        print(f"[{now.isoformat()}] Next send at {next_run.isoformat()} (in {wait/3600:.1f}h)")
        time.sleep(wait)
        try:
            run_once()
        except Exception as exc:
            print(f"[{datetime.now(BEIRUT_TZ).isoformat()}] Daily job failed: {exc}")


if __name__ == "__main__":
    main()