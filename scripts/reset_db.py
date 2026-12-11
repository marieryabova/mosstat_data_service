"""Полная пересборка БД: схема → справочники → загрузка всех наборов данных."""

import logging
import sys
from functools import partial
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from app import models  # noqa: F401  # регистрирует таблицы в Base.metadata
from app.db import Base, SessionLocal, engine
from app.loader import load_disease, load_fact_yearly, load_ipc, load_medical_staff
from scripts.seed_db import seed_disease_classes, seed_indicators
from src.processors.disease import DiseaseProcessor
from src.processors.income import IncomeProcessor
from src.processors.ipc import IPCProcessor
from src.processors.poverty import PovertyProcessor
from src.processors.medical_staff import MedicalStaffProcessor

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

# Конвейер загрузок: (имя набора, процессор, loader).
# medical_staff добавим сюда, когда будет готов его процессор.
STEPS = [
    ("ipc", IPCProcessor, load_ipc),
    ("income", IncomeProcessor, partial(load_fact_yearly, log_code="income")),
    ("poverty", PovertyProcessor, partial(load_fact_yearly, log_code="poverty")),
    ("disease", DiseaseProcessor, load_disease),
    ("medical_staff", MedicalStaffProcessor, load_medical_staff),  # ← новая строка
]

SUMMARY_SQL = """
    SELECT 'ipc'           AS t, count(*) AS rows FROM ipc
    UNION ALL SELECT 'fact_yearly',   count(*) FROM fact_yearly
    UNION ALL SELECT 'indicator',     count(*) FROM indicator
    UNION ALL SELECT 'disease_class', count(*) FROM disease_class
    UNION ALL SELECT 'disease',       count(*) FROM disease
    UNION ALL SELECT 'medical_staff', count(*) FROM medical_staff
    UNION ALL SELECT 'data_load_log', count(*) FROM data_load_log
"""


def rebuild_schema() -> None:
    """Удаляет и пересоздаёт все таблицы (порядок FK SQLAlchemy учтёт сам)."""
    Base.metadata.drop_all(bind=engine)
    logger.info("Все таблицы удалены")
    Base.metadata.create_all(bind=engine)
    logger.info("Все таблицы созданы")


def seed_reference() -> None:
    with SessionLocal() as session:
        a1, u1 = seed_indicators(session)
        a2, u2 = seed_disease_classes(session)
        session.commit()
    logger.info(f"Справочники: indicator +{a1}/~{u1}, disease_class +{a2}/~{u2}")


def load_all() -> None:
    for name, proc_cls, loader in STEPS:
        df = proc_cls(RAW / f"{name}.xlsx").process()
        rows = loader(df)
        logger.info(f"{name}: загружено {rows} строк")


def print_summary() -> None:
    print("\n=== Итог пересборки ===")
    print(pd.read_sql(text(SUMMARY_SQL), engine).to_string(index=False))


def main() -> None:
    if "-y" not in sys.argv:
        answer = input(
            "Все данные в БД будут удалены и загружены заново. Продолжить? [y/N]: "
        )
        if answer.strip().lower() != "y":
            print("Отменено.")
            return

    rebuild_schema()
    seed_reference()
    if "--no-load" not in sys.argv:
        load_all()
    print_summary()


if __name__ == "__main__":
    main()
