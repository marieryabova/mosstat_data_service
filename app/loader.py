import logging
from datetime import date

import pandas as pd
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import select

from app.db import SessionLocal
from app.models import (
    IPC,
    DataLoadLog,
    Disease,
    DiseaseClass,
    FactYearly,
    Indicator,
    MedicalStaff,
)

logger = logging.getLogger(__name__)


def load_ipc(df: pd.DataFrame, source: str = "rosstat_site") -> int:
    """
    Загружает DataFrame ИПЦ в таблицу ipc (upsert).
    Ожидаемые колонки: year, month, ipc_type, value.
    Возвращает число обработанных строк.
    """
    required = {"year", "month", "ipc_type", "value"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"В DataFrame не хватает колонок: {missing}")

    records = df.to_dict(orient="records")
    if not records:
        logger.warning("Передан пустой DataFrame — нечего загружать")
        return 0

    stmt = insert(IPC).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=["year", "month", "ipc_type"],
        set_={"value": stmt.excluded.value},
    )

    with SessionLocal() as session:
        session.execute(stmt)
        rows = len(records)  # rowcount драйвера для batch-upsert ненадёжен (-1)

        session.add(
            DataLoadLog(
                source=source,
                status="success",
                indicator_code="ipc",
                period_from=date(int(df["year"].min()), 1, 1),
                period_to=date(int(df["year"].max()), 12, 31),
                rows_inserted=rows,
            )
        )
        session.commit()

    logger.info(f"Загружено строк в ipc: {rows}")
    return rows


def load_fact_yearly(
    df: pd.DataFrame, source: str = "rosstat_site", log_code: str = "income"
) -> int:
    """
    Загружает годовые показатели в таблицу fact_yearly (upsert).
    Ожидаемые колонки: year, indicator_code, value (+ опционально is_preliminary).
    Коды должны существовать в справочнике indicator.
    log_code — метка набора данных для data_load_log ('income', 'poverty', ...).
    """
    required = {"year", "indicator_code", "value"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"В DataFrame не хватает колонок: {missing}")

    if df.empty:
        logger.warning("Передан пустой DataFrame — нечего загружать")
        return 0

    with SessionLocal() as session:
        # 1. Резолв indicator_code → indicator_id
        codes = df["indicator_code"].unique().tolist()
        pairs = session.execute(
            select(Indicator.id, Indicator.code).where(Indicator.code.in_(codes))
        ).all()
        code_to_id = {code: id_ for id_, code in pairs}

        unknown = sorted(set(codes) - set(code_to_id))
        if unknown:
            raise ValueError(
                f"Коды отсутствуют в справочнике indicator: {unknown}. "
                f"Запустите: python -m scripts.seed_db"
            )

        # 2. Записи
        records = [
            {
                "indicator_id": code_to_id[r["indicator_code"]],
                "year": int(r["year"]),
                "value": float(r["value"]),
                "is_preliminary": bool(r.get("is_preliminary", False)),
            }
            for r in df.to_dict(orient="records")
        ]

        # 3. Upsert по (indicator_id, year)
        stmt = insert(FactYearly).values(records)
        stmt = stmt.on_conflict_do_update(
            index_elements=["indicator_id", "year"],
            set_={
                "value": stmt.excluded.value,
                "is_preliminary": stmt.excluded.is_preliminary,
            },
        )
        session.execute(stmt)
        rows = len(records)

        session.add(
            DataLoadLog(
                source=source,
                status="success",
                indicator_code=log_code,  # ← было жёстко "income"
                period_from=date(int(df["year"].min()), 1, 1),
                period_to=date(int(df["year"].max()), 12, 31),
                rows_inserted=rows,
            )
        )
        session.commit()

    logger.info(f"Загружено строк в fact_yearly: {rows}")
    return rows


def load_disease(df: pd.DataFrame, source: str = "rosstat_site") -> int:
    """
    Загружает заболеваемость в таблицу disease (upsert).
    Ожидаемые колонки: disease_class, year, measure_type, value.
    Названия классов должны существовать в справочнике disease_class.
    """
    required = {"disease_class", "year", "measure_type", "value"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"В DataFrame не хватает колонок: {missing}")

    if df.empty:
        logger.warning("Передан пустой DataFrame — нечего загружать")
        return 0

    with SessionLocal() as session:
        # 1. Резолв названия класса → id справочника
        names = df["disease_class"].unique().tolist()
        pairs = session.execute(
            select(DiseaseClass.id, DiseaseClass.name).where(
                DiseaseClass.name.in_(names)
            )
        ).all()
        name_to_id = {name: id_ for id_, name in pairs}

        unknown = sorted(set(names) - set(name_to_id))
        if unknown:
            raise ValueError(
                f"Классы болезней не найдены в справочнике disease_class: {unknown}"
            )

        # 2. Записи
        records = [
            {
                "disease_class_id": name_to_id[r["disease_class"]],
                "year": int(r["year"]),
                "measure_type": r["measure_type"],
                "value": float(r["value"]),
            }
            for r in df.to_dict(orient="records")
        ]

        # 3. Upsert по (disease_class_id, year, measure_type)
        stmt = insert(Disease).values(records)
        stmt = stmt.on_conflict_do_update(
            index_elements=["disease_class_id", "year", "measure_type"],
            set_={"value": stmt.excluded.value},
        )
        session.execute(stmt)
        rows = len(records)

        session.add(
            DataLoadLog(
                source=source,
                status="success",
                indicator_code="disease",
                period_from=date(int(df["year"].min()), 1, 1),
                period_to=date(int(df["year"].max()), 12, 31),
                rows_inserted=rows,
            )
        )
        session.commit()

    logger.info(f"Загружено строк в disease: {rows}")
    return rows


def load_medical_staff(df: pd.DataFrame, source: str = "rosstat_site") -> int:
    """
    Загружает медкадры в таблицу medical_staff (upsert).
    Ожидаемые колонки: year, staff_type, measure_type, value.
    """
    required = {"year", "staff_type", "measure_type", "value"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"В DataFrame не хватает колонок: {missing}")

    if df.empty:
        logger.warning("Передан пустой DataFrame — нечего загружать")
        return 0

    records = df.to_dict(orient="records")

    stmt = insert(MedicalStaff).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=["staff_type", "year", "measure_type"],
        set_={"value": stmt.excluded.value},
    )

    with SessionLocal() as session:
        session.execute(stmt)
        rows = len(records)

        session.add(
            DataLoadLog(
                source=source,
                status="success",
                indicator_code="medical_staff",
                period_from=date(int(df["year"].min()), 1, 1),
                period_to=date(int(df["year"].max()), 12, 31),
                rows_inserted=rows,
            )
        )
        session.commit()

    logger.info(f"Загружено строк в medical_staff: {rows}")
    return rows
