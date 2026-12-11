import pandas as pd
from sqlalchemy import text

from app.db import engine

QUERIES = {
    "Строк в таблицах": """
        SELECT 'ipc' AS t, count(*) FROM ipc
        UNION ALL SELECT 'fact_yearly', count(*) FROM fact_yearly
        UNION ALL SELECT 'indicator', count(*) FROM indicator
        UNION ALL SELECT 'disease_class', count(*) FROM disease_class
        UNION ALL SELECT 'disease', count(*) FROM disease
        UNION ALL SELECT 'medical_staff', count(*) FROM medical_staff
    """,
    "fact_yearly по показателям": """
        SELECT i.code, count(*) AS n, min(f.year) AS y0, max(f.year) AS y1
        FROM fact_yearly f JOIN indicator i ON i.id = f.indicator_id
        GROUP BY i.code ORDER BY i.code
    """,
    "ИПЦ по типам": """
        SELECT ipc_type, count(*) AS n, min(year) AS y0, max(year) AS y1
        FROM ipc GROUP BY ipc_type
    """,
    "Журнал загрузок": """
        SELECT loaded_at, indicator_code, status, rows_inserted
        FROM data_load_log ORDER BY loaded_at DESC LIMIT 10
    """,
    "Классы болезней": """
        SELECT count(*) AS classes FROM disease_class
    """,
    "Заболеваемость по мерам": """
        SELECT measure_type, count(*) AS n, min(year) AS y0, max(year) AS y1
        FROM disease GROUP BY measure_type ORDER BY measure_type
    """,
    "Медкадры по мерам": """
        SELECT staff_type, measure_type, count(*) AS n,
               min(year) AS y0, max(year) AS y1
        FROM medical_staff GROUP BY staff_type, measure_type ORDER BY 1, 2
    """,
}


def main():
    for title, sql in QUERIES.items():
        print(f"\n=== {title} ===")
        print(pd.read_sql(text(sql), engine).to_string(index=False))


if __name__ == "__main__":
    main()
