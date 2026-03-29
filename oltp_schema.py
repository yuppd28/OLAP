import os
import sqlite3
from datetime import datetime, timedelta

import pandas as pd
import numpy as np
from tkinter import messagebox

from src.config import OLTP_DB, CSV_PATH


def ensure_oltp_ready():
    os.makedirs(os.path.dirname(OLTP_DB), exist_ok=True)

    conn = sqlite3.connect(OLTP_DB)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS trips_oltp(
            trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_date TEXT,
            trip_time TEXT,
            car_id TEXT,
            car_type TEXT,
            driver_id TEXT,
            from_location TEXT,
            to_location TEXT,
            distance REAL,
            cost REAL,
            status TEXT,
            created_at TEXT,
            is_transferred INTEGER DEFAULT 0,
            transferred_at TEXT
        )
    """)
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM trips_oltp")
    count = cur.fetchone()[0]

    if count >= 500:
        conn.close()
        return

    if not os.path.exists(CSV_PATH):
        conn.close()
        messagebox.showwarning("OLTP", f"Не знайдено CSV:\n{CSV_PATH}")
        return

    df = pd.read_csv(CSV_PATH)

    if "trip_distance" not in df.columns or "fare_amount" not in df.columns:
        conn.close()
        messagebox.showerror("OLTP", "У CSV мають бути колонки trip_distance і fare_amount")
        return

    rng = np.random.default_rng(42)

    start_dt = datetime(2025, 9, 1, 0, 0, 0)
    end_dt = datetime(2026, 2, 28, 23, 59, 0)
    total_seconds = int((end_dt - start_dt).total_seconds())
    rand_seconds = rng.integers(0, total_seconds, size=len(df))
    trip_dt = [start_dt + timedelta(seconds=int(s)) for s in rand_seconds]

    cars = [f"CAR_{i:03d}" for i in range(1, 51)]
    drivers = [f"DRIVER_{i:03d}" for i in range(1, 21)]
    car_types = ["Седан", "Позашляховик", "Мінівен", "Електро"]
    locations = [f"ЗОНА_{i:02d}" for i in range(1, 21)]

    oltp = pd.DataFrame()
    oltp["trip_date"] = [d.date().isoformat() for d in trip_dt]
    oltp["trip_time"] = [d.time().replace(microsecond=0).isoformat() for d in trip_dt]
    oltp["car_id"] = rng.choice(cars, size=len(df))
    oltp["car_type"] = rng.choice(car_types, size=len(df), p=[0.55, 0.25, 0.15, 0.05])
    oltp["driver_id"] = rng.choice(drivers, size=len(df))
    oltp["from_location"] = rng.choice(locations, size=len(df))
    oltp["to_location"] = rng.choice(locations, size=len(df))
    oltp["distance"] = pd.to_numeric(df["trip_distance"], errors="coerce")
    oltp["cost"] = pd.to_numeric(df["fare_amount"], errors="coerce")

    u = rng.random(len(df))
    oltp["status"] = np.where(u < 0.03, "Скасовано", np.where(u < 0.15, "Затримано", "Виконано"))

    # created_at робимо близьким до дати поїздки
    oltp["created_at"] = [
        f"{d.date().isoformat()} {d.time().replace(microsecond=0).isoformat()}"
        for d in trip_dt
    ]
    oltp["is_transferred"] = 0
    oltp["transferred_at"] = None

    oltp = oltp.dropna(subset=["distance", "cost"])
    oltp = oltp[(oltp["distance"] >= 0) & (oltp["cost"] >= 0)].copy()

    if len(oltp) < 500:
        reps = int(np.ceil(500 / max(len(oltp), 1)))
        oltp = pd.concat([oltp] * reps, ignore_index=True)
        oltp = oltp.sample(n=700, random_state=42).reset_index(drop=True)

    cur.execute("DELETE FROM trips_oltp")
    conn.commit()

    records = list(
        oltp[[
            "trip_date", "trip_time", "car_id", "car_type", "driver_id",
            "from_location", "to_location", "distance", "cost", "status",
            "created_at", "is_transferred", "transferred_at"
        ]].itertuples(index=False, name=None)
    )

    cur.executemany("""
        INSERT INTO trips_oltp
        (trip_date, trip_time, car_id, car_type, driver_id,
         from_location, to_location, distance, cost, status,
         created_at, is_transferred, transferred_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, records)

    conn.commit()
    conn.close()