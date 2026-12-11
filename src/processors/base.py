import logging
from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


class BaseProcessor(ABC):
    def __init__(self, raw_path: Path, processed_path: Path | None = None):
        self.raw_path = Path(raw_path)
        self.processed_path = Path(processed_path) if processed_path else None

        if not self.raw_path.exists():
            raise FileNotFoundError(f"Исходный файл не найден: {self.raw_path}")

    @abstractmethod
    def load_and_clean(self) -> pd.DataFrame:
        pass

    @abstractmethod
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        pass

    def save(self, df: pd.DataFrame) -> None:
        if self.processed_path is None:
            logger.debug("processed_path не задан — CSV не сохраняется")
            return
        self.processed_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(self.processed_path, index=False, encoding="utf-8-sig")

    def process(self) -> pd.DataFrame:
        df = self.load_and_clean()
        df = self.transform(df)
        self.save(df)
        logger.info(f"Обработка завершена. Сохранено в: {self.processed_path}")
        return df
