# src/processors/poverty.py
import logging

import pandas as pd

from src.processors.base import BaseProcessor

logger = logging.getLogger(__name__)


class PovertyProcessor(BaseProcessor):
    """
    Уровень бедности по г. Москве (2011–2025).

    Выход: year, indicator_code, value, is_preliminary.
    """

    INDICATOR_CODE = "poverty_rate"
    PRELIMINARY_MARKER = "предварительн"

    def load_and_clean(self) -> pd.DataFrame:
        raw = pd.read_excel(self.raw_path, header=None)
        logger.info(f"Размер сырого листа: {raw.shape}")

        df = raw.iloc[:, :2].copy()
        df.columns = ["year_raw", "value"]

        # Год извлекаем из текста: '2025 (предварительные данные)' → 2025
        df["year_raw"] = df["year_raw"].astype(str)
        df["year"] = df["year_raw"].str.extract(r"(20\d{2})")[0]
        df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")

        # Флаг предварительности — по тексту ячейки, а не по хардкоду года
        df["is_preliminary"] = df["year_raw"].str.contains(
            self.PRELIMINARY_MARKER, case=False, na=False
        )

        df["value"] = pd.to_numeric(df["value"], errors="coerce")

        # Заголовок и сноски содержат годы, но не имеют числового значения → уйдут
        before = len(df)
        df = df.dropna(subset=["year", "value"]).reset_index(drop=True)
        logger.info(
            f"Отброшено служебных строк: {before - len(df)}, осталось: {len(df)}"
        )
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()

        df["indicator_code"] = self.INDICATOR_CODE
        df["year"] = df["year"].astype(int)
        df["value"] = df["value"].astype(float)
        df["is_preliminary"] = df["is_preliminary"].astype(bool)

        df = df[["year", "indicator_code", "value", "is_preliminary"]]
        df = df.drop_duplicates(subset=["year"], keep="last")
        df = df.sort_values("year").reset_index(drop=True)

        logger.info(
            f"Готово: {len(df)} строк, годы {df['year'].min()}–{df['year'].max()}, "
            f"предварительные: {df.loc[df['is_preliminary'], 'year'].tolist()}"
        )
        return df
