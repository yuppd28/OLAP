import os
import pandas as pd
from tkinter import messagebox

from src.config import DWH_DB
from src.db.connections import connect_oltp, connect_dwh


def get_period_from_time(time_str: str) -> str:
    try:
        hour = int(str(time_str).split(":")[0])
    except Exception:
        return "Невідомо"

    if 0 <= hour < 6:
        return "Ніч"
    elif 6 <= hour < 12:
        return "Ранок"
    elif 12 <= hour < 18:
        return "День"
    return "Вечір"


def _ensure_dwh_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fact_trips(
            trip_id INTEGER PRIMARY KEY,
            trip_date TEXT,
            trip_time TEXT,
            period TEXT,
            year INTEGER,
            month INTEGER,
            day INTEGER,
            car_id TEXT,
            car_type TEXT,
            driver_id TEXT,
            from_location TEXT,
            to_location TEXT,
            distance REAL,
            cost REAL,
            status TEXT
        )
    """)
    conn.commit()


def transfer_period_to_dwh(date_from: str, date_to: str, etl_log=None):
    conn_oltp = None
    conn_dwh = None

    try:
        conn_oltp = connect_oltp()

        df = pd.read_sql(
            """
            SELECT * FROM trips_oltp
            WHERE trip_date BETWEEN ? AND ?
            ORDER BY trip_date, trip_time
            """,
            conn_oltp,
            params=(date_from, date_to)
        )

        if df.empty:
            messagebox.showinfo("ETL", f"За період {date_from} - {date_to} записів не знайдено.")
            return False

        dt = pd.to_datetime(df["trip_date"], errors="coerce")
        df["year"] = dt.dt.year
        df["month"] = dt.dt.month
        df["day"] = dt.dt.day
        df["period"] = df["trip_time"].apply(get_period_from_time)

        dwh_df = df[[
            "trip_id",
            "trip_date",
            "trip_time",
            "period",
            "year",
            "month",
            "day",
            "car_id",
            "car_type",
            "driver_id",
            "from_location",
            "to_location",
            "distance",
            "cost",
            "status"
        ]].copy()

        os.makedirs(os.path.dirname(DWH_DB), exist_ok=True)
        conn_dwh = connect_dwh()
        _ensure_dwh_table(conn_dwh)

        old = pd.read_sql("SELECT * FROM fact_trips", conn_dwh)
        merged = pd.concat([old, dwh_df], ignore_index=True)
        merged = merged.drop_duplicates(subset=["trip_id"]).reset_index(drop=True)
        merged.to_sql("fact_trips", conn_dwh, if_exists="replace", index=False)

        conn_oltp.execute(
            "DELETE FROM trips_oltp WHERE trip_date BETWEEN ? AND ?",
            (date_from, date_to)
        )
        conn_oltp.commit()

        if etl_log:
            etl_log.insert("end", f"Період переносу: {date_from} - {date_to}\n")
            etl_log.insert("end", f"Перенесено у сховище: {len(dwh_df)} записів\n")
            etl_log.insert("end", "Записи за цей період видалені з операційної БД.\n")
            etl_log.see("end")

        messagebox.showinfo(
            "ETL",
            f"Готово ✅\nУ сховище перенесено {len(dwh_df)} записів.\n"
            f"Вони видалені з OLTP."
        )
        return True

    except Exception as e:
        if etl_log:
            etl_log.insert("end", f"ПОМИЛКА ETL: {type(e).__name__}: {e}\n")
            etl_log.see("end")
        messagebox.showerror("ETL", f"Помилка переносу в DWH:\n{type(e).__name__}: {e}")
        return False

    finally:
        if conn_oltp is not None:
            try:
                conn_oltp.close()
            except Exception:
                pass
        if conn_dwh is not None:
            try:
                conn_dwh.close()
            except Exception:
                pass


def check_dwh():
    if not os.path.exists(DWH_DB):
        messagebox.showinfo("DWH", "Сховище ще не створене.")
        return

    try:
        conn = connect_dwh()
        tabs = pd.read_sql(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name",
            conn
        )["name"].tolist()

        counts = {}
        for t in tabs:
            counts[t] = pd.read_sql(f"SELECT COUNT(*) as c FROM {t}", conn)["c"][0]

        conn.close()

        msg = "Таблиці DWH:\n" + "\n".join([f"- {k}: {v}" for k, v in counts.items()])
        messagebox.showinfo("DWH", msg)

    except Exception as e:
        messagebox.showerror("DWH", f"Помилка:\n{type(e).__name__}: {e}")