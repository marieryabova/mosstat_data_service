"""Реестр наборов данных и конвейер обновления: скачать → обработать → загрузить."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.loader import (
    load_disease,
    load_fact_yearly,
    load_ipc,
    load_medical_staff,
)
from app.models import DataLoadLog
from src.processors.disease import DiseaseProcessor
from src.processors.income import IncomeProcessor
from src.processors.ipc import IPCProcessor
from src.processors.medical_staff import MedicalStaffProcessor
from src.processors.poverty import PovertyProcessor

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    processor: type
    loader: Callable[..., int]
    raw_file: str

    @property
    def raw_path(self) -> Path:
        return RAW_DIR / self.raw_file


# Единый реестр
DATASETS: dict[str, DatasetSpec] = {
    "ipc": DatasetSpec("ipc", IPCProcessor, load_ipc, "ipc.xlsx"),
    "income": DatasetSpec(
        "income",
        IncomeProcessor,
        lambda df, source: load_fact_yearly(df, source=source, log_code="income"),
        "income.xlsx",
    ),
    "poverty": DatasetSpec(
        "poverty",
        PovertyProcessor,
        lambda df, source: load_fact_yearly(df, source=source, log_code="poverty"),
        "poverty.xlsx",
    ),
    "disease": DatasetSpec("disease", DiseaseProcessor, load_disease, "disease.xlsx"),
    "medical_staff": DatasetSpec(
        "medical_staff",
        MedicalStaffProcessor,
        load_medical_staff,
        "medical_staff.xlsx",
    ),
}


# Скачивание с сайта
def _site_registry() -> dict:
    """Берёт реестр Indicator из src/main.py (id → Indicator)."""
    from src import main as src_main

    for attr in ("INDICATORS", "indicators", "INDICATOR_LIST"):
        reg = getattr(src_main, attr, None)
        if reg:
            return {ind.id: ind for ind in reg}
    raise RuntimeError(
        "В src/main.py не найден реестр показателей "
        "(ожидался список INDICATORS из src.models.Indicator)"
    )


def download_from_site(name: str) -> Path:
    """Скачивает сырой файл через Parser"""
    from src.parser import Parser

    indicator = _site_registry()[name]
    return Path(Parser(indicator).download())


# Обновление набора с fallback-логикой
def _log_failed(name: str, error: str) -> None:
    with SessionLocal() as session:
        session.add(
            DataLoadLog(
                source="rosstat_site",
                status="failed",
                indicator_code=name,
                rows_inserted=0,
                error_message=error,
            )
        )
        session.commit()


def refresh(name: str, prefer_site: bool = True) -> dict:
    """
    Обновляет набор данных.
    1) Пытается скачать с сайта (source='rosstat_site').
    2) Сайт недоступен → берёт кэш из data/raw (source='cached').
    3) Нет и кэша → пишет status='failed' в data_load_log, данные не грузит.
    """
    spec = DATASETS[name]
    source, error = "cached", None

    if prefer_site:
        try:
            download_from_site(name)
            source = "rosstat_site"
        except Exception as e:
            logger.warning(f"Сайт недоступен ({name}): {e}. Берём кэш.")
            error = str(e)

    if not spec.raw_path.exists():
        message = error or f"Нет кэша: {spec.raw_path}"
        _log_failed(name, message)
        return {
            "name": name,
            "status": "failed",
            "source": source,
            "rows": 0,
            "error": message,
        }

    df = spec.processor(raw_path=spec.raw_path).process()
    rows = spec.loader(df, source=source)
    return {
        "name": name,
        "status": "success",
        "source": source,
        "rows": rows,
        "error": error,
    }


def refresh_all(prefer_site: bool = True) -> list[dict]:
    return [refresh(name, prefer_site) for name in DATASETS]


# Статусы для UI (последняя запись лога по каждому набору)
def load_status() -> pd.DataFrame:
    sql = """
        SELECT DISTINCT ON (indicator_code)
               indicator_code, loaded_at, source, status, rows_inserted, error_message
        FROM data_load_log
        ORDER BY indicator_code, loaded_at DESC
    """
    return pd.read_sql(text(sql), engine)
