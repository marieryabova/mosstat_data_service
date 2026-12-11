"""Слой запросов к БД для интерфейса сервиса (пункт 4: «отдавать пользователю»)."""

import pandas as pd
from sqlalchemy import text

from app.db import engine

TABLES = {
    "ipc",
    "fact_yearly",
    "indicator",
    "disease_class",
    "disease",
    "medical_staff",
    "data_load_log",
}


def _read(sql: str, **params) -> pd.DataFrame:
    return pd.read_sql(text(sql), engine, params=params or None)


def _filters(*pairs: tuple[str, str, object]) -> tuple[str, dict]:
    """
    Собирает WHERE из троек (колонка, имя параметра, значение).
    Значения None пропускаются: фильтр просто не попадает в запрос.
    Обходит ограничение psycopg3 на NULL-параметры
    (psycopg.errors.AmbiguousParameter в шаблоне ':x IS NULL OR col = :x').
    """
    clauses, params = [], {}
    for column, name, value in pairs:
        if value is not None:
            clauses.append(f"{column} = :{name}")
            params[name] = value
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


# ------------------------------------------------------------
# Медкадры (пример из задания)
# ------------------------------------------------------------
def get_medical_staff(year: int | None = None) -> pd.DataFrame:
    where, params = _filters(("year", "year", year))
    return _read(
        f"""
        SELECT year, staff_type, measure_type, value
        FROM medical_staff
        {where}
        ORDER BY year, staff_type, measure_type
        """,
        **params,
    )


def answer_medical_staff(year: int) -> str:
    """Готовый текстовый ответ в духе примера из задания."""
    df = get_medical_staff(year)
    if df.empty:
        return f"За {year} год данных о медицинских кадрах нет."

    def val(staff, measure):
        row = df[(df["staff_type"] == staff) & (df["measure_type"] == measure)]
        return float(row["value"].iloc[0]) if not row.empty else float("nan")

    return (
        f"Численность медицинских кадров г. Москвы за {year} год:\n"
        f"врачи — {val('doctors', 'absolute'):,.0f} чел. "
        f"({val('doctors', 'per_10000'):.1f} на 10 000 населения);\n"
        f"средний медперсонал — {val('nurses', 'absolute'):,.0f} чел. "
        f"({val('nurses', 'per_10000'):.1f} на 10 000 населения)."
    )


# ------------------------------------------------------------
# Остальные наборы
# ------------------------------------------------------------
def get_ipc(year: int | None = None, ipc_type: str | None = None) -> pd.DataFrame:
    where, params = _filters(("year", "year", year), ("ipc_type", "ipc_type", ipc_type))
    return _read(
        f"""
        SELECT year, month, ipc_type, value
        FROM ipc
        {where}
        ORDER BY year, month, ipc_type
        """,
        **params,
    )


def get_fact_yearly(
    code: str | None = None, category: str | None = None, year: int | None = None
) -> pd.DataFrame:
    where, params = _filters(
        ("i.code", "code", code),
        ("i.category", "category", category),
        ("f.year", "year", year),
    )
    return _read(
        f"""
        SELECT i.code, i.name, i.unit, f.year, f.value, f.is_preliminary
        FROM fact_yearly f JOIN indicator i ON i.id = f.indicator_id
        {where}
        ORDER BY i.code, f.year
        """,
        **params,
    )


def get_disease(
    year: int | None = None,
    measure_type: str | None = None,
    class_code: str | None = None,
) -> pd.DataFrame:
    where, params = _filters(
        ("d.year", "year", year),
        ("d.measure_type", "measure_type", measure_type),
        ("c.code", "class_code", class_code),
    )
    return _read(
        f"""
        SELECT c.code, c.name, d.year, d.measure_type, d.value
        FROM disease d JOIN disease_class c ON c.id = d.disease_class_id
        {where}
        ORDER BY c.code, d.year, d.measure_type
        """,
        **params,
    )


def get_indicators() -> pd.DataFrame:
    return _read(
        "SELECT code, name, unit, category FROM indicator ORDER BY category, code"
    )


def get_dataset_counts() -> dict[str, int]:
    """Счётчики строк по логическим наборам (для метрик на главной)."""
    return {
        "ipc": int(_read("SELECT count(*) AS n FROM ipc")["n"].iloc[0]),
        "income": int(
            _read(
                "SELECT count(*) AS n FROM fact_yearly f "
                "JOIN indicator i ON i.id = f.indicator_id WHERE i.category = 'income'"
            )["n"].iloc[0]
        ),
        "poverty": int(
            _read(
                "SELECT count(*) AS n FROM fact_yearly f "
                "JOIN indicator i ON i.id = f.indicator_id WHERE i.code = 'poverty_rate'"
            )["n"].iloc[0]
        ),
        "disease": int(_read("SELECT count(*) AS n FROM disease")["n"].iloc[0]),
        "medical_staff": int(
            _read("SELECT count(*) AS n FROM medical_staff")["n"].iloc[0]
        ),
    }


# ------------------------------------------------------------
# Просмотр произвольной таблицы (страница 3)
# ------------------------------------------------------------
def get_table(name: str, limit: int = 200) -> pd.DataFrame:
    if name not in TABLES:
        raise ValueError(f"Недопустимое имя таблицы: {name}")
    return pd.read_sql(
        text(f"SELECT * FROM {name} ORDER BY 1 LIMIT :lim"),
        engine,
        params={"lim": limit},
    )
