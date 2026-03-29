REPORT_SQL = {
    "r1": """
        SELECT year AS Рік,
               month AS Місяць,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY year, month
        ORDER BY year, month
    """,

    "r2": """
        SELECT status AS Статус,
               COUNT(*) AS Кількість
        FROM fact_trips
        GROUP BY status
        ORDER BY Кількість DESC
    """,

    "r3": """
        SELECT car_type AS ТипАвто,
               ROUND(AVG(distance), 2) AS СередняВідстань,
               ROUND(AVG(cost), 2) AS СередняВартість
        FROM fact_trips
        GROUP BY car_type
        ORDER BY СередняВідстань DESC
    """,

    "r4": """
        SELECT driver_id AS Водій,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY driver_id
        ORDER BY Виручка DESC
    """,

    "r5": """
        SELECT from_location AS Звідки,
               to_location AS Куди,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY from_location, to_location
        ORDER BY КількістьПоїздок DESC
        LIMIT 20
    """,

    "r6": """
        SELECT period AS Період,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY period
        ORDER BY КількістьПоїздок DESC
    """,

    "status_share": """
        SELECT status AS Статус,
               COUNT(*) AS Кількість
        FROM fact_trips
        GROUP BY status
        ORDER BY Кількість DESC
    """,

    "top3_drivers": """
        SELECT driver_id AS Водій,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY driver_id
        ORDER BY Виручка DESC
        LIMIT 3
    """,

    "top3_routes": """
        SELECT from_location AS Звідки,
               to_location AS Куди,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY from_location, to_location
        ORDER BY Виручка DESC
        LIMIT 3
    """,

    "top3_car_types": """
        SELECT car_type AS ТипАвто,
               COUNT(*) AS КількістьПоїздок,
               ROUND(SUM(cost), 2) AS Виручка
        FROM fact_trips
        GROUP BY car_type
        ORDER BY Виручка DESC
        LIMIT 3
    """,

    "rank1": """
        WITH base AS (
            SELECT driver_id AS driver_id,
                   ROUND(SUM(cost), 2) AS total_cost
            FROM fact_trips
            GROUP BY driver_id
        )
        SELECT 'ТОП' AS Рейтинг, driver_id AS Водій, total_cost AS Виручка
        FROM (SELECT driver_id, total_cost FROM base ORDER BY total_cost DESC LIMIT 10)
        UNION ALL
        SELECT 'АНТИ-ТОП' AS Рейтинг, driver_id AS Водій, total_cost AS Виручка
        FROM (SELECT driver_id, total_cost FROM base ORDER BY total_cost ASC LIMIT 10)
    """,

    "rank2": """
        WITH base AS (
            SELECT car_id AS car_id,
                   car_type AS car_type,
                   ROUND(SUM(distance), 2) AS total_distance
            FROM fact_trips
            GROUP BY car_id, car_type
        )
        SELECT 'ТОП' AS Рейтинг, car_id AS Авто, car_type AS ТипАвто, total_distance AS ЗагальнаВідстань
        FROM (SELECT car_id, car_type, total_distance FROM base ORDER BY total_distance DESC LIMIT 10)
        UNION ALL
        SELECT 'АНТИ-ТОП' AS Рейтинг, car_id AS Авто, car_type AS ТипАвто, total_distance AS ЗагальнаВідстань
        FROM (SELECT car_id, car_type, total_distance FROM base ORDER BY total_distance ASC LIMIT 10)
    """,

    "rank3": """
        WITH base AS (
            SELECT from_location AS from_loc,
                   to_location AS to_loc,
                   COUNT(*) AS trips_count
            FROM fact_trips
            GROUP BY from_location, to_location
        )
        SELECT 'ТОП' AS Рейтинг, from_loc AS Звідки, to_loc AS Куди, trips_count AS КількістьПоїздок
        FROM (SELECT from_loc, to_loc, trips_count FROM base ORDER BY trips_count DESC LIMIT 10)
        UNION ALL
        SELECT 'АНТИ-ТОП' AS Рейтинг, from_loc AS Звідки, to_loc AS Куди, trips_count AS КількістьПоїздок
        FROM (SELECT from_loc, to_loc, trips_count FROM base ORDER BY trips_count ASC LIMIT 10)
    """
}


def get_report_sql(code: str) -> str:
    return REPORT_SQL.get(code, "")