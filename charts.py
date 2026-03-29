import pandas as pd
import matplotlib.pyplot as plt


def build_figure(code: str, conn):
    if code == "c1":
        df = pd.read_sql("""
            SELECT year AS Year, month AS Month, SUM(cost) AS TotalCost
            FROM fact_trips
            GROUP BY year, month
            ORDER BY year, month
        """, conn)

        x = df.apply(lambda r: f"{int(r['Year'])}-{int(r['Month']):02d}", axis=1)
        y = df["TotalCost"]

        fig = plt.Figure(figsize=(8, 4))
        ax = fig.add_subplot(111)
        ax.plot(x, y, marker="o")
        ax.set_title("Виручка за місяцями")
        ax.set_xlabel("Місяць")
        ax.set_ylabel("Виручка, грн")
        ax.tick_params(axis="x", rotation=45)
        fig.tight_layout()
        return fig

    if code == "c2":
        df = pd.read_sql("""
            SELECT year AS Year, month AS Month, COUNT(*) AS TripsCount
            FROM fact_trips
            GROUP BY year, month
            ORDER BY year, month
        """, conn)

        x = df.apply(lambda r: f"{int(r['Year'])}-{int(r['Month']):02d}", axis=1)
        y = df["TripsCount"]

        fig = plt.Figure(figsize=(8, 4))
        ax = fig.add_subplot(111)
        ax.plot(x, y, marker="o")
        ax.set_title("Кількість поїздок за місяцями")
        ax.set_xlabel("Місяць")
        ax.set_ylabel("Кількість поїздок")
        ax.tick_params(axis="x", rotation=45)
        fig.tight_layout()
        return fig

    if code == "c3":
        df = pd.read_sql("""
            SELECT year AS Year, month AS Month, AVG(distance) AS AvgDistance
            FROM fact_trips
            GROUP BY year, month
            ORDER BY year, month
        """, conn)

        x = df.apply(lambda r: f"{int(r['Year'])}-{int(r['Month']):02d}", axis=1)
        y = df["AvgDistance"]

        fig = plt.Figure(figsize=(8, 4))
        ax = fig.add_subplot(111)
        ax.bar(x, y)
        ax.set_title("Середня відстань за місяцями")
        ax.set_xlabel("Місяць")
        ax.set_ylabel("Середня відстань, км")
        ax.tick_params(axis="x", rotation=45)
        fig.tight_layout()
        return fig

    if code == "c4":
        df = pd.read_sql("""
            SELECT status AS StatusName, COUNT(*) AS TripsCount
            FROM fact_trips
            GROUP BY status
            ORDER BY TripsCount DESC
        """, conn)

        fig = plt.Figure(figsize=(7, 4))
        ax = fig.add_subplot(111)
        ax.pie(df["TripsCount"], labels=df["StatusName"], autopct="%1.1f%%")
        ax.set_title("Частка поїздок за статусами")
        fig.tight_layout()
        return fig

    if code == "c5":
        df = pd.read_sql("""
            SELECT driver_id AS DriverID, SUM(cost) AS TotalCost
            FROM fact_trips
            GROUP BY driver_id
            ORDER BY TotalCost DESC
            LIMIT 10
        """, conn)

        fig = plt.Figure(figsize=(8, 4))
        ax = fig.add_subplot(111)
        ax.bar(df["DriverID"], df["TotalCost"])
        ax.set_title("Топ-10 водіїв за виручкою")
        ax.set_xlabel("Водій")
        ax.set_ylabel("Виручка, грн")
        ax.tick_params(axis="x", rotation=45)
        fig.tight_layout()
        return fig

    if code == "c6":
        df = pd.read_sql("""
            SELECT car_type AS CarType, SUM(cost) AS TotalCost
            FROM fact_trips
            GROUP BY car_type
            ORDER BY TotalCost DESC
        """, conn)

        fig = plt.Figure(figsize=(8, 4))
        ax = fig.add_subplot(111)
        ax.bar(df["CarType"], df["TotalCost"])
        ax.set_title("Виручка за типами авто")
        ax.set_xlabel("Тип авто")
        ax.set_ylabel("Виручка, грн")
        fig.tight_layout()
        return fig

    return None