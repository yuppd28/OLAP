import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import pandas as pd
from PIL import Image, ImageTk, ImageDraw
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from src.config import OLTP_DB, DWH_DB
from src.db.connections import connect_oltp, connect_dwh
from src.db.dwh_etl import transfer_period_to_dwh, check_dwh
from src.olap.queries import get_report_sql
from src.olap.charts import build_figure


def make_modern_button(app, parent, text, command, kind="primary"):
    btn = tk.Label(parent, text=text, cursor="hand2", padx=14, pady=10, font=("Segoe UI", 10, "bold"))

    def on_enter(_):
        if kind == "primary":
            btn.configure(bg=app.theme.button_hover, fg=app.theme.button_fg)
        else:
            btn.configure(bg=app.theme.border, fg=app.theme.text)

    def on_leave(_):
        if kind == "primary":
            btn.configure(bg=app.theme.button_bg, fg=app.theme.button_fg)
        else:
            btn.configure(bg=app.theme.ghost_bg, fg=app.theme.text)

    btn.bind("<Button-1>", lambda e: command())
    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)

    if kind == "primary":
        btn.configure(bg=app.theme.button_bg, fg=app.theme.button_fg)
    else:
        btn.configure(bg=app.theme.ghost_bg, fg=app.theme.text)

    return btn


def show_df_in_tree(tree: ttk.Treeview, df: pd.DataFrame):
    tree.delete(*tree.get_children())
    tree["columns"] = list(df.columns)
    for c in df.columns:
        tree.heading(c, text=c)
        tree.column(c, width=150, anchor="center")
    for _, r in df.iterrows():
        tree.insert("", tk.END, values=list(r))


def build_all_tabs(app):
    # ============================================================
    # TAB 1: OLTP (CRUD)
    # ============================================================
    oltp_root = tk.Frame(app.tab_oltp, bg=app.theme.app_bg)
    oltp_root.pack(fill="both", expand=True)

    toolbar = tk.Frame(oltp_root, bg=app.theme.app_bg)
    toolbar.pack(fill="x", pady=10)

    info = tk.Label(
        toolbar,
        text=f"Операційна БД: {OLTP_DB}",
        bg=app.theme.app_bg,
        fg=app.theme.subtext,
        font=("Segoe UI", 10)
    )
    info.pack(side="right")

    filter_frame = tk.Frame(oltp_root, bg=app.theme.app_bg)
    filter_frame.pack(fill="x", padx=6, pady=(0, 8))

    tk.Label(
        filter_frame,
        text="Фільтр по даті (YYYY-MM-DD):",
        bg=app.theme.app_bg,
        fg=app.theme.text,
        font=("Segoe UI", 10)
    ).pack(side="left")

    date_filter_entry = tk.Entry(filter_frame, width=14)
    date_filter_entry.pack(side="left", padx=8)

    cols = (
        "trip_id", "trip_date", "trip_time", "car_id", "car_type",
        "driver_id", "from_location", "to_location", "distance", "cost", "status"
    )

    wrap = tk.Frame(oltp_root, bg=app.theme.app_bg)
    wrap.pack(fill="both", expand=True, padx=6, pady=6)

    tree = ttk.Treeview(wrap, columns=cols, show="headings")
    vsb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
    hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")

    wrap.grid_rowconfigure(0, weight=1)
    wrap.grid_columnconfigure(0, weight=1)

    for c in cols:
        tree.heading(c, text=c)
        tree.column(c, width=110, anchor="center")

    status_lbl = tk.Label(
        oltp_root,
        text="Готово",
        bg=app.theme.app_bg,
        fg=app.theme.subtext,
        font=("Segoe UI", 10)
    )
    status_lbl.pack(fill="x", padx=10, pady=(0, 8))

    def load_oltp(filter_date=None):
        try:
            conn = connect_oltp()

            if filter_date:
                df = pd.read_sql(
                    "SELECT * FROM trips_oltp WHERE trip_date = ? ORDER BY trip_id DESC",
                    conn,
                    params=(filter_date,)
                )
            else:
                df = pd.read_sql(
                    "SELECT * FROM trips_oltp ORDER BY trip_id DESC LIMIT 2000",
                    conn
                )

            conn.close()
        except Exception as e:
            messagebox.showerror("OLTP", f"Помилка читання OLTP:\n{e}")
            return

        tree.delete(*tree.get_children())
        for _, row in df.iterrows():
            tree.insert("", tk.END, values=list(row))

        if filter_date:
            status_lbl.configure(text=f"Знайдено записів за {filter_date}: {len(df)}")
        else:
            status_lbl.configure(text=f"Завантажено записів: {len(df)} (показано останні 2000)")

    def apply_date_filter():
        filter_date = date_filter_entry.get().strip()

        if not filter_date:
            messagebox.showinfo("Фільтр", "Введи дату у форматі YYYY-MM-DD")
            return

        try:
            datetime.strptime(filter_date, "%Y-%m-%d")
        except Exception:
            messagebox.showerror("Фільтр", "Дата має бути у форматі YYYY-MM-DD")
            return

        load_oltp(filter_date=filter_date)

    def clear_date_filter():
        date_filter_entry.delete(0, tk.END)
        load_oltp()

    def get_selected_trip_id():
        sel = tree.selection()
        if not sel:
            return None
        values = tree.item(sel[0])["values"]
        return values[0] if values else None

    def trip_form_window(title: str, mode: str, initial=None):
        win = tk.Toplevel(app)
        win.title(title)
        win.geometry("560x500")
        win.grab_set()

        frame = tk.Frame(win, padx=14, pady=14)
        frame.pack(fill="both", expand=True)

        fields = [
            "trip_date", "trip_time", "car_id", "car_type",
            "driver_id", "from_location", "to_location",
            "distance", "cost", "status"
        ]

        hints = {
            "trip_date": "YYYY-MM-DD",
            "trip_time": "HH:MM:SS",
            "status": "Виконано / Затримано / Скасовано"
        }

        entries = {}

        for i, f in enumerate(fields):
            tk.Label(frame, text=f, font=("Segoe UI", 10, "bold")).grid(row=i, column=0, sticky="w", pady=6)
            e = tk.Entry(frame, width=34)
            e.grid(row=i, column=1, sticky="w", pady=6)
            if f in hints:
                tk.Label(frame, text=hints[f], fg="#6b7280").grid(row=i, column=2, sticky="w", padx=6)
            entries[f] = e

        if initial:
            for f in fields:
                val = initial.get(f, "")
                entries[f].insert(0, "" if val is None else str(val))
        else:
            now = datetime.now()
            entries["trip_date"].insert(0, now.date().isoformat())
            entries["trip_time"].insert(0, now.time().replace(microsecond=0).isoformat())
            entries["status"].insert(0, "Виконано")

        def validate(vals):
            try:
                datetime.strptime(vals["trip_date"], "%Y-%m-%d")
            except Exception:
                return False, "trip_date має бути у форматі YYYY-MM-DD"

            try:
                datetime.strptime(vals["trip_time"], "%H:%M:%S")
            except Exception:
                return False, "trip_time має бути у форматі HH:MM:SS"

            try:
                float(vals["distance"])
                float(vals["cost"])
            except Exception:
                return False, "distance і cost мають бути числами"

            if vals["status"] not in {"Виконано", "Затримано", "Скасовано"}:
                return False, "status має бути Виконано / Затримано / Скасовано"

            if not vals["car_id"] or not vals["driver_id"] or not vals["from_location"] or not vals["to_location"]:
                return False, "car_id / driver_id / from_location / to_location не можуть бути порожні"

            return True, ""

        def save():
            vals = {f: entries[f].get().strip() for f in fields}
            ok, msg = validate(vals)
            if not ok:
                messagebox.showerror("Перевірка", msg)
                return

            try:
                conn = connect_oltp()
                if mode == "add":
                    conn.execute("""
                        INSERT INTO trips_oltp
                        (trip_date, trip_time, car_id, car_type, driver_id, from_location, to_location, distance, cost, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        vals["trip_date"], vals["trip_time"], vals["car_id"], vals["car_type"],
                        vals["driver_id"], vals["from_location"], vals["to_location"],
                        float(vals["distance"]), float(vals["cost"]), vals["status"]
                    ))
                else:
                    trip_id = initial["trip_id"]
                    conn.execute("""
                        UPDATE trips_oltp
                        SET trip_date=?, trip_time=?, car_id=?, car_type=?, driver_id=?,
                            from_location=?, to_location=?, distance=?, cost=?, status=?
                        WHERE trip_id=?
                    """, (
                        vals["trip_date"], vals["trip_time"], vals["car_id"], vals["car_type"],
                        vals["driver_id"], vals["from_location"], vals["to_location"],
                        float(vals["distance"]), float(vals["cost"]), vals["status"],
                        trip_id
                    ))
                conn.commit()
                conn.close()
            except Exception as e:
                messagebox.showerror("Збереження", f"Помилка:\n{e}")
                return

            win.destroy()
            load_oltp()

        btns = tk.Frame(frame)
        btns.grid(row=len(fields), column=0, columnspan=3, pady=14, sticky="w")

        tk.Button(btns, text="Зберегти", command=save, width=14).pack(side="left")
        tk.Button(btns, text="Скасувати", command=win.destroy, width=14).pack(side="left", padx=10)

    def add_trip():
        trip_form_window("Додати перевезення", "add")

    def edit_trip():
        trip_id = get_selected_trip_id()
        if trip_id is None:
            messagebox.showinfo("Редагування", "Вибери запис у таблиці.")
            return

        conn = connect_oltp()
        df = pd.read_sql("SELECT * FROM trips_oltp WHERE trip_id = ?", conn, params=(trip_id,))
        conn.close()

        if df.empty:
            messagebox.showerror("Редагування", "Запис не знайдено.")
            return

        trip_form_window("Редагувати перевезення", "edit", initial=df.iloc[0].to_dict())

    def delete_trip():
        trip_id = get_selected_trip_id()
        if trip_id is None:
            messagebox.showinfo("Видалення", "Вибери запис у таблиці.")
            return

        if not messagebox.askyesno("Підтвердження", f"Видалити запис trip_id={trip_id}?"):
            return

        try:
            conn = connect_oltp()
            conn.execute("DELETE FROM trips_oltp WHERE trip_id=?", (trip_id,))
            conn.commit()
            conn.close()
            load_oltp()
        except Exception as e:
            messagebox.showerror("Видалення", f"Помилка:\n{e}")

    def import_csv_to_oltp():
        file_path = filedialog.askopenfilename(
            title="Виберіть CSV файл",
            filetypes=[("CSV files", "*.csv")]
        )

        if not file_path:
            return

        try:
            df = pd.read_csv(file_path)
        except Exception as e:
            messagebox.showerror("Імпорт", f"Не вдалося прочитати CSV:\n{e}")
            return

        required_cols = [
            "trip_date", "trip_time", "car_id", "car_type",
            "driver_id", "from_location", "to_location",
            "distance", "cost", "status"
        ]

        missing = [col for col in required_cols if col not in df.columns]
        if missing:
            messagebox.showerror(
                "Імпорт",
                "У файлі відсутні потрібні колонки:\n" + ", ".join(missing)
            )
            return

        try:
            conn = connect_oltp()
            records = list(df[required_cols].itertuples(index=False, name=None))
            conn.executemany("""
                INSERT INTO trips_oltp
                (trip_date, trip_time, car_id, car_type, driver_id, from_location, to_location, distance, cost, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, records)
            conn.commit()
            conn.close()
        except Exception as e:
            messagebox.showerror("Імпорт", f"Помилка запису в OLTP:\n{e}")
            return

        load_oltp()
        messagebox.showinfo("Імпорт", f"Успішно завантажено {len(df)} записів у операційну БД.")

    make_modern_button(app, toolbar, "Оновити", load_oltp).pack(side="left", padx=6)
    make_modern_button(app, toolbar, "Імпорт CSV", import_csv_to_oltp).pack(side="left", padx=6)
    make_modern_button(app, toolbar, "Додати", add_trip).pack(side="left", padx=6)
    make_modern_button(app, toolbar, "Редагувати", edit_trip, kind="ghost").pack(side="left", padx=6)
    make_modern_button(app, toolbar, "Видалити", delete_trip, kind="ghost").pack(side="left", padx=6)

    make_modern_button(app, filter_frame, "Застосувати фільтр", apply_date_filter).pack(side="left", padx=8)
    make_modern_button(app, filter_frame, "Скинути фільтр", clear_date_filter, kind="ghost").pack(side="left", padx=4)

    load_oltp()

    # ============================================================
    # TAB 2: ETL
    # ============================================================
    etl_root = tk.Frame(app.tab_etl, bg=app.theme.app_bg)
    etl_root.pack(fill="both", expand=True, padx=10, pady=10)

    etl_title = tk.Label(
        etl_root,
        text="ETL: Перенесення з операційної БД у сховище",
        font=("Segoe UI", 16, "bold"),
        bg=app.theme.app_bg,
        fg=app.theme.text
    )
    etl_title.pack(anchor="w")

    etl_desc = tk.Label(
        etl_root,
        text="Вкажіть період, за який потрібно перенести записи з OLTP у DWH.",
        font=("Segoe UI", 11),
        bg=app.theme.app_bg,
        fg=app.theme.subtext
    )
    etl_desc.pack(anchor="w", pady=(6, 14))

    period_frame = tk.Frame(etl_root, bg=app.theme.app_bg)
    period_frame.pack(fill="x", pady=(0, 12))

    tk.Label(period_frame, text="Дата від:", bg=app.theme.app_bg, fg=app.theme.text, font=("Segoe UI", 10)).pack(side="left")
    date_from_entry = tk.Entry(period_frame, width=14)
    date_from_entry.pack(side="left", padx=8)

    tk.Label(period_frame, text="Дата до:", bg=app.theme.app_bg, fg=app.theme.text, font=("Segoe UI", 10)).pack(side="left")
    date_to_entry = tk.Entry(period_frame, width=14)
    date_to_entry.pack(side="left", padx=8)

    dwh_view_frame = tk.Frame(etl_root, bg=app.theme.app_bg)
    dwh_view_frame.pack(fill="x", pady=(0, 12))

    tk.Label(dwh_view_frame, text="Показати сховище в програмі від:", bg=app.theme.app_bg, fg=app.theme.text, font=("Segoe UI", 10)).pack(side="left")
    dwh_date_from_entry = tk.Entry(dwh_view_frame, width=14)
    dwh_date_from_entry.pack(side="left", padx=8)

    tk.Label(dwh_view_frame, text="до:", bg=app.theme.app_bg, fg=app.theme.text, font=("Segoe UI", 10)).pack(side="left")
    dwh_date_to_entry = tk.Entry(dwh_view_frame, width=14)
    dwh_date_to_entry.pack(side="left", padx=8)

    btn_row = tk.Frame(etl_root, bg=app.theme.app_bg)
    btn_row.pack(anchor="w", pady=(0, 10))

    etl_log = tk.Text(etl_root, height=12)
    etl_log.pack(fill="x", expand=False)
    etl_log.insert("end", "Лог ETL...\n")

    dwh_console_label = tk.Label(
        etl_root,
        text="Консоль сховища (DWH):",
        font=("Segoe UI", 11, "bold"),
        bg=app.theme.app_bg,
        fg=app.theme.text
    )
    dwh_console_label.pack(anchor="w", pady=(12, 6))

    dwh_console_wrap = tk.Frame(etl_root, bg=app.theme.app_bg)
    dwh_console_wrap.pack(fill="both", expand=True)

    dwh_console = tk.Text(dwh_console_wrap, wrap="none", font=("Consolas", 10))
    dwh_console_vsb = ttk.Scrollbar(dwh_console_wrap, orient="vertical", command=dwh_console.yview)
    dwh_console_hsb = ttk.Scrollbar(dwh_console_wrap, orient="horizontal", command=dwh_console.xview)
    dwh_console.configure(yscrollcommand=dwh_console_vsb.set, xscrollcommand=dwh_console_hsb.set)

    dwh_console.grid(row=0, column=0, sticky="nsew")
    dwh_console_vsb.grid(row=0, column=1, sticky="ns")
    dwh_console_hsb.grid(row=1, column=0, sticky="ew")

    dwh_console_wrap.grid_rowconfigure(0, weight=1)
    dwh_console_wrap.grid_columnconfigure(0, weight=1)

    def run_etl_clicked():
        date_from = date_from_entry.get().strip()
        date_to = date_to_entry.get().strip()

        if not date_from or not date_to:
            messagebox.showerror("ETL", "Потрібно вказати дату від і дату до.")
            return

        try:
            datetime.strptime(date_from, "%Y-%m-%d")
            datetime.strptime(date_to, "%Y-%m-%d")
        except Exception:
            messagebox.showerror("ETL", "Дати мають бути у форматі YYYY-MM-DD")
            return

        ok = transfer_period_to_dwh(date_from=date_from, date_to=date_to, etl_log=etl_log)
        if ok:
            load_oltp()

    def show_dwh_in_program():
        try:
            dwh_console.delete("1.0", tk.END)

            if not os.path.exists(DWH_DB):
                dwh_console.insert(tk.END, "Сховище ще не створене.\n")
                return

            date_from = dwh_date_from_entry.get().strip()
            date_to = dwh_date_to_entry.get().strip()

            conn = connect_dwh()

            if date_from and date_to:
                try:
                    datetime.strptime(date_from, "%Y-%m-%d")
                    datetime.strptime(date_to, "%Y-%m-%d")
                except Exception:
                    conn.close()
                    messagebox.showerror("DWH", "Дати мають бути у форматі YYYY-MM-DD")
                    return

                df = pd.read_sql(
                    """
                    SELECT * FROM fact_trips
                    WHERE trip_date BETWEEN ? AND ?
                    ORDER BY trip_date DESC, trip_time DESC
                    """,
                    conn,
                    params=(date_from, date_to)
                )
                header = f"ВМІСТ СХОВИЩА DWH\nПЕРІОД: {date_from} - {date_to}\n"
            else:
                df = pd.read_sql(
                    "SELECT * FROM fact_trips ORDER BY trip_date DESC, trip_time DESC",
                    conn
                )
                header = "ВМІСТ СХОВИЩА DWH\nУСІ ЗАПИСИ\n"

            conn.close()

            dwh_console.insert(tk.END, "=" * 120 + "\n")
            dwh_console.insert(tk.END, header)
            dwh_console.insert(tk.END, "=" * 120 + "\n")

            if df.empty:
                dwh_console.insert(tk.END, "У сховищі немає записів за вказаний період.\n")
                return

            pd.set_option("display.max_rows", None)
            pd.set_option("display.max_columns", None)
            pd.set_option("display.width", 2000)
            pd.set_option("display.max_colwidth", None)

            dwh_console.insert(tk.END, df.to_string(index=False))
            dwh_console.insert(tk.END, "\n" + "=" * 120 + "\n")

        except Exception as e:
            messagebox.showerror("DWH", f"Помилка показу сховища:\n{type(e).__name__}: {e}")

    make_modern_button(app, btn_row, "Перенести в сховище", run_etl_clicked).pack(side="left")
    make_modern_button(app, btn_row, "Перевірити сховище", check_dwh, kind="ghost").pack(side="left", padx=10)
    make_modern_button(app, btn_row, "Показати сховище", show_dwh_in_program, kind="ghost").pack(side="left", padx=10)

    # ============================================================
    # TAB 3: OLAP
    # ============================================================
    # ============================================================
    # TAB 3: OLAP
    # ============================================================
    olap_root = tk.Frame(app.tab_olap, bg=app.theme.app_bg)
    olap_root.pack(fill="both", expand=True)

    # --------- ЛІВА ПАНЕЛЬ ЗІ СКРОЛОМ ----------
    left_container = tk.Frame(olap_root, bg=app.theme.app_bg)
    left_container.pack(side="left", fill="y")

    left_canvas = tk.Canvas(left_container, bg=app.theme.app_bg, highlightthickness=0, width=320)
    left_scrollbar = ttk.Scrollbar(left_container, orient="vertical", command=left_canvas.yview)
    left_scrollable = tk.Frame(left_canvas, bg=app.theme.app_bg)

    left_scrollable.bind(
        "<Configure>",
        lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
    )

    left_window = left_canvas.create_window((0, 0), window=left_scrollable, anchor="nw")

    def _on_left_canvas_configure(event):
        left_canvas.itemconfig(left_window, width=event.width)

    left_canvas.bind("<Configure>", _on_left_canvas_configure)
    left_canvas.configure(yscrollcommand=left_scrollbar.set)

    def _left_mousewheel(event):
        left_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _bind_left_mousewheel(_event):
        left_canvas.bind_all("<MouseWheel>", _left_mousewheel)

    def _unbind_left_mousewheel(_event):
        left_canvas.unbind_all("<MouseWheel>")

    left_canvas.bind("<Enter>", _bind_left_mousewheel)
    left_canvas.bind("<Leave>", _unbind_left_mousewheel)

    left_canvas.pack(side="left", fill="y", expand=False)
    left_scrollbar.pack(side="right", fill="y")

    # --------- ПРАВА ЧАСТИНА ----------
    right_container = tk.Frame(olap_root, bg=app.theme.app_bg)
    right_container.pack(side="right", fill="both", expand=True)

    canvas = tk.Canvas(right_container, bg=app.theme.app_bg, highlightthickness=0)
    scrollbar = ttk.Scrollbar(right_container, orient="vertical", command=canvas.yview)
    scrollable = tk.Frame(canvas, bg=app.theme.app_bg)

    def _on_scrollable_configure(_event):
        canvas.configure(scrollregion=canvas.bbox("all"))

    scrollable.bind("<Configure>", _on_scrollable_configure)

    canvas_window = canvas.create_window((0, 0), window=scrollable, anchor="nw")

    def _on_canvas_configure(event):
        canvas.itemconfig(canvas_window, width=event.width)
        canvas.configure(scrollregion=canvas.bbox("all"))

    canvas.bind("<Configure>", _on_canvas_configure)
    canvas.configure(yscrollcommand=scrollbar.set)

    def _mousewheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _bind_mousewheel(_event):
        canvas.bind_all("<MouseWheel>", _mousewheel)

    def _unbind_mousewheel(_event):
        canvas.unbind_all("<MouseWheel>")

    canvas.bind("<Enter>", _bind_mousewheel)
    canvas.bind("<Leave>", _unbind_mousewheel)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # --------- ВМІСТ ЛІВОЇ ПАНЕЛІ ----------
    tk.Label(left_scrollable, text="OLAP: Звіти", font=("Segoe UI", 13, "bold"),
             bg=app.theme.app_bg, fg=app.theme.text).pack(anchor="w", pady=(0, 10), padx=10)

    # --------- ПРАВА ВЕРХНЯ ТАБЛИЦЯ ----------
    top = tk.Frame(scrollable, bg=app.theme.app_bg)
    top.pack(fill="both", expand=True, padx=10, pady=10)

    olap_tree = ttk.Treeview(top, show="headings")
    vsb2 = ttk.Scrollbar(top, orient="vertical", command=olap_tree.yview)
    hsb2 = ttk.Scrollbar(top, orient="horizontal", command=olap_tree.xview)
    olap_tree.configure(yscrollcommand=vsb2.set, xscrollcommand=hsb2.set)

    olap_tree.grid(row=0, column=0, sticky="nsew")
    vsb2.grid(row=0, column=1, sticky="ns")
    hsb2.grid(row=1, column=0, sticky="ew")

    top.grid_rowconfigure(0, weight=1)
    top.grid_columnconfigure(0, weight=1)

    chart_frame = tk.Frame(scrollable, bg=app.theme.app_bg)
    chart_frame.pack(fill="both", expand=True, padx=10, pady=(10, 20))

    hint = tk.Label(
        chart_frame,
        text="Порада: спочатку перенеси записи в сховище, а потім відкривай звіти й графіки.",
        bg=app.theme.app_bg,
        fg=app.theme.subtext,
        font=("Segoe UI", 10)
    )
    hint.pack(anchor="w")

    def require_dwh():
        if not os.path.exists(DWH_DB):
            messagebox.showinfo("OLAP", "Сховище ще не створене. Спочатку виконай перенесення.")
            return False

        try:
            conn = connect_dwh()
            cnt = pd.read_sql("SELECT COUNT(*) AS c FROM fact_trips", conn)["c"][0]
            conn.close()
            if cnt == 0:
                messagebox.showinfo("OLAP", "У сховищі ще немає записів.")
                return False
        except Exception as e:
            messagebox.showerror("OLAP", f"Помилка перевірки сховища:\n{type(e).__name__}: {e}")
            return False

        return True

    def run_report(code: str):
        if not require_dwh():
            return

        sql = get_report_sql(code)
        if not sql:
            messagebox.showerror("OLAP", "Невідомий звіт.")
            return

        conn = connect_dwh()
        try:
            df = pd.read_sql(sql, conn)
            conn.close()
            show_df_in_tree(olap_tree, df)
        except Exception as e:
            conn.close()
            messagebox.showerror("OLAP", f"Помилка запиту:\n{type(e).__name__}: {e}")

    def render_figure(fig):
        for w in chart_frame.winfo_children()[1:]:
            w.destroy()
        canvas_fig = FigureCanvasTkAgg(fig, master=chart_frame)
        canvas_fig.draw()
        canvas_fig.get_tk_widget().pack(fill="both", expand=True)
        chart_frame.update_idletasks()
        scrollable.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))

    def draw_chart(code: str):
        if not require_dwh():
            return

        conn = connect_dwh()
        try:
            fig = build_figure(code, conn)
            conn.close()
            if fig is None:
                messagebox.showerror("Графіки", "Невідомий графік.")
                return
            render_figure(fig)
        except Exception as e:
            conn.close()
            messagebox.showerror("Графіки", f"Помилка побудови графіка:\n{type(e).__name__}: {e}")

    make_modern_button(app, left_scrollable, "Звіт 1: Виручка по місяцях", lambda: run_report("r1")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Звіт 2: К-сть по статусах", lambda: run_report("r2")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Звіт 3: Середня відстань по типах авто", lambda: run_report("r3")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Звіт 4: Виручка по водіях", lambda: run_report("r4")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Звіт 5: Топ маршрутів", lambda: run_report("r5")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Звіт 6: По періодах", lambda: run_report("r6")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Звіт 7: Частка статусів", lambda: run_report("status_share")).pack(fill="x", pady=5, padx=10)

    tk.Label(left_scrollable, text="Top 3 зрізи", font=("Segoe UI", 13, "bold"),
             bg=app.theme.app_bg, fg=app.theme.text).pack(anchor="w", pady=(18, 10), padx=10)

    make_modern_button(app, left_scrollable, "Top 3 водії", lambda: run_report("top3_drivers"), kind="ghost").pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Top 3 маршрути", lambda: run_report("top3_routes"), kind="ghost").pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Top 3 типи авто", lambda: run_report("top3_car_types"), kind="ghost").pack(fill="x", pady=5, padx=10)

    tk.Label(left_scrollable, text="Графіки", font=("Segoe UI", 13, "bold"),
             bg=app.theme.app_bg, fg=app.theme.text).pack(anchor="w", pady=(18, 10), padx=10)

    make_modern_button(app, left_scrollable, "Лінія: Виручка по місяцях", lambda: draw_chart("c1")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Лінія: Кількість поїздок по місяцях", lambda: draw_chart("c2")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Стовпчики: Середня відстань по місяцях", lambda: draw_chart("c3")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Кругова: Частка статусів", lambda: draw_chart("c4"), kind="ghost").pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Стовпчики: Топ-10 водіїв", lambda: draw_chart("c5"), kind="ghost").pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Стовпчики: Виручка по типах авто", lambda: draw_chart("c6"), kind="ghost").pack(fill="x", pady=5, padx=10)

    tk.Label(left_scrollable, text="Рейтинги", font=("Segoe UI", 13, "bold"),
             bg=app.theme.app_bg, fg=app.theme.text).pack(anchor="w", pady=(18, 10), padx=10)

    make_modern_button(app, left_scrollable, "Рейтинг 1: Водії", lambda: run_report("rank1")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Рейтинг 2: Авто", lambda: run_report("rank2")).pack(fill="x", pady=5, padx=10)
    make_modern_button(app, left_scrollable, "Рейтинг 3: Маршрути", lambda: run_report("rank3")).pack(fill="x", pady=5, padx=10)

    # ============================================================
    # TAB 4: AUTHOR
    # ============================================================
    author_root = tk.Frame(app.tab_author, bg=app.theme.app_bg)
    author_root.pack(fill="both", expand=True)

    container = tk.Frame(author_root, bg=app.theme.app_bg)
    container.place(relx=0.5, rely=0.5, anchor="center")

    card = tk.Frame(container, bd=1, highlightthickness=1, highlightbackground=app.theme.border)
    card.pack()

    header = tk.Frame(card, height=120, bg=app.theme.header_bg)
    header.pack(fill="x")
    header.pack_propagate(False)

    header_title = tk.Label(header, text="Профіль розробника", font=("Segoe UI", 20, "bold"),
                            bg=app.theme.header_bg, fg="white")
    header_title.place(x=22, y=34)

    header_sub = tk.Label(header, text="Transport OLTP -> DWH -> OLAP System", font=("Segoe UI", 11),
                          bg=app.theme.header_bg, fg="white")
    header_sub.place(x=24, y=74)

    content = tk.Frame(card, bg=app.theme.card_bg)
    content.pack(fill="both", expand=True, padx=22, pady=22)

    left_a = tk.Frame(content, bg=app.theme.card_bg)
    left_a.grid(row=0, column=0, sticky="n")
    right_a = tk.Frame(content, bg=app.theme.card_bg)
    right_a.grid(row=0, column=1, padx=(18, 0), sticky="nw")

    avatar_size = 164
    author_img_holder = {"img": None}

    def circle_crop(img: Image.Image, size: int) -> Image.Image:
        img = img.convert("RGBA")
        img = img.resize((size, size))
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, size, size), fill=255)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(img, (0, 0), mask)
        return out

    avatar_label = tk.Label(left_a, bd=0, highlightthickness=0, bg=app.theme.card_bg)
    avatar_label.pack(pady=(0, 12))

    def set_default_avatar():
        size = avatar_size
        img = Image.new("RGBA", (size, size), (79, 70, 229, 255))
        draw = ImageDraw.Draw(img)
        draw.ellipse((8, 8, size - 8, size - 8), outline=(255, 255, 255, 180), width=3)
        draw.text((size * 0.32, size * 0.30), "DK", fill=(255, 255, 255, 255))
        avatar = circle_crop(img, size)
        author_img_holder["img"] = ImageTk.PhotoImage(avatar)
        avatar_label.configure(image=author_img_holder["img"])

    def load_author_photo():
        file_path = filedialog.askopenfilename(
            title="Виберіть фото",
            filetypes=[("Image files", "*.jpg *.jpeg *.png")]
        )
        if not file_path:
            return
        try:
            img = Image.open(file_path)
            avatar = circle_crop(img, avatar_size)
            author_img_holder["img"] = ImageTk.PhotoImage(avatar)
            avatar_label.configure(image=author_img_holder["img"])
        except Exception as e:
            messagebox.showerror("Помилка", f"Не вдалося відкрити фото:\n{e}")

    set_default_avatar()

    make_modern_button(app, left_a, "Завантажити фото", load_author_photo).pack(fill="x")
    make_modern_button(app, left_a, "Очистити", set_default_avatar, kind="ghost").pack(fill="x", pady=(10, 0))

    name_lbl = tk.Label(right_a, text="Клюшніченко Дарина Євгеніївна", font=("Segoe UI", 16, "bold"),
                        bg=app.theme.card_bg, fg=app.theme.text)
    name_lbl.pack(anchor="w")

    role_lbl = tk.Label(right_a, text="Розробник ПЗ • Аналітик даних", font=("Segoe UI", 11),
                        bg=app.theme.card_bg, fg=app.theme.subtext)
    role_lbl.pack(anchor="w", pady=(4, 10))

    chips = tk.Frame(right_a, bg=app.theme.card_bg)
    chips.pack(anchor="w", pady=(0, 14))

    chip1 = tk.Label(chips, text="Stack: Python + SQLite + Tkinter", padx=10, pady=6, font=("Segoe UI", 9),
                     bg=app.theme.ghost_bg, fg=app.theme.text)
    chip2 = tk.Label(chips, text="Предметна область: транспортні перевезення", padx=10, pady=6, font=("Segoe UI", 9),
                     bg=app.theme.ghost_bg, fg=app.theme.text)
    chip3 = tk.Label(chips, text="Модель: OLTP -> DWH -> OLAP", padx=10, pady=6, font=("Segoe UI", 9),
                     bg=app.theme.ghost_bg, fg=app.theme.text)

    chip1.grid(row=0, column=0, padx=(0, 8), pady=(0, 8), sticky="w")
    chip2.grid(row=0, column=1, padx=(0, 8), pady=(0, 8), sticky="w")
    chip3.grid(row=1, column=0, padx=(0, 8), pady=(0, 0), sticky="w")

    about_title = tk.Label(right_a, text="Опис", font=("Segoe UI", 12, "bold"),
                           bg=app.theme.card_bg, fg=app.theme.text)
    about_title.pack(anchor="w")

    about_txt = tk.Label(
        right_a,
        text=("Програма працює з операційною OLTP-базою, переносить записи у DWH\n"
              "та виконує аналіз тільки через сховище."),
        font=("Segoe UI", 10),
        justify="left",
        bg=app.theme.card_bg,
        fg=app.theme.subtext
    )
    about_txt.pack(anchor="w", pady=(6, 0))

    footer = tk.Frame(card, height=1, bg=app.theme.border)
    footer.pack(fill="x")


def apply_theme_hook():
    oltp_root.configure(bg=app.theme.app_bg)
    toolbar.configure(bg=app.theme.app_bg)
    filter_frame.configure(bg=app.theme.app_bg)
    wrap.configure(bg=app.theme.app_bg)
    status_lbl.configure(bg=app.theme.app_bg, fg=app.theme.subtext)
    info.configure(bg=app.theme.app_bg, fg=app.theme.subtext)

    etl_root.configure(bg=app.theme.app_bg)
    etl_title.configure(bg=app.theme.app_bg, fg=app.theme.text)
    etl_desc.configure(bg=app.theme.app_bg, fg=app.theme.subtext)
    period_frame.configure(bg=app.theme.app_bg)
    dwh_view_frame.configure(bg=app.theme.app_bg)
    btn_row.configure(bg=app.theme.app_bg)
    dwh_console_label.configure(bg=app.theme.app_bg, fg=app.theme.text)

    olap_root.configure(bg=app.theme.app_bg)
    left_container.configure(bg=app.theme.app_bg)
    left_canvas.configure(bg=app.theme.app_bg)
    left_scrollable.configure(bg=app.theme.app_bg)

    right_container.configure(bg=app.theme.app_bg)
    canvas.configure(bg=app.theme.app_bg)
    scrollable.configure(bg=app.theme.app_bg)
    top.configure(bg=app.theme.app_bg)
    chart_frame.configure(bg=app.theme.app_bg)
    hint.configure(bg=app.theme.app_bg, fg=app.theme.subtext)

    author_root.configure(bg=app.theme.app_bg)
    container.configure(bg=app.theme.app_bg)
    card.configure(highlightbackground=app.theme.border, highlightcolor=app.theme.border, bg=app.theme.card_bg)
    header.configure(bg=app.theme.header_bg)
    header_title.configure(bg=app.theme.header_bg)
    header_sub.configure(bg=app.theme.header_bg)
    content.configure(bg=app.theme.card_bg)
    left_a.configure(bg=app.theme.card_bg)
    right_a.configure(bg=app.theme.card_bg)
    avatar_label.configure(bg=app.theme.card_bg)
    name_lbl.configure(bg=app.theme.card_bg, fg=app.theme.text)
    role_lbl.configure(bg=app.theme.card_bg, fg=app.theme.subtext)
    chips.configure(bg=app.theme.card_bg)
    for chip in [chip1, chip2, chip3]:
        chip.configure(bg=app.theme.ghost_bg, fg=app.theme.text)
    about_title.configure(bg=app.theme.card_bg, fg=app.theme.text)
    about_txt.configure(bg=app.theme.card_bg, fg=app.theme.subtext)
    footer.configure(bg=app.theme.border)