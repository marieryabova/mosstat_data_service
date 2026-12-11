import logging

import pandas as pd

from src.processors.base import BaseProcessor

logger = logging.getLogger(__name__)


class MedicalStaffProcessor(BaseProcessor):
    """
    Численность медицинских кадров по г. Москве (2020–2024).

    Выход: year, staff_type, measure_type, value — 20 строк.
    """

    HEADER_ROW = 2
    COLUMNS = [
        "year",
        "doctors_absolute",
        "doctors_per_10000",
        "nurses_absolute",
        "nurses_per_10000",
    ]

    def load_and_clean(self) -> pd.DataFrame:
        raw = pd.read_excel(self.raw_path, header=self.HEADER_ROW)
        logger.info(f"Размер сырого листа: {raw.shape}")

        if raw.shape[1] != len(self.COLUMNS):
            raise ValueError(
                f"Ожидалось {len(self.COLUMNS)} колонок, получено {raw.shape[1]}: "
                f"{list(raw.columns)}"
            )
        raw.columns = self.COLUMNS

        # Строки с годами (в ноутбуке iloc[1:6]);
        # подзаголовок и сноски не содержат 20xx и уходят в NaN
        raw["year"] = pd.to_numeric(
            raw["year"].astype(str).str.extract(r"(20\d{2})")[0], errors="coerce"
        )
        df = raw.dropna(subset=["year"]).copy()
        df["year"] = df["year"].astype(int)

        for col in self.COLUMNS[1:]:
            df[col] = pd.to_numeric(
                df[col]
                .astype(str)
                .str.strip()
                .str.replace(",", ".", regex=False)
                .str.replace(r"\d\)$", "", regex=True)
                .str.replace(r"[^\d.]", "", regex=True),
                errors="coerce",
            )

        logger.info(f"Строк с распознанными годами: {len(df)}")
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        long = df.melt(id_vars=["year"], var_name="field", value_name="value")
        long = long.dropna(subset=["value"]).reset_index(drop=True)

        long["staff_type"] = (
            long["field"]
            .str.startswith("doctors")
            .map({True: "doctors", False: "nurses"})
        )
        long["measure_type"] = (
            long["field"]
            .str.endswith("per_10000")
            .map({True: "per_10000", False: "absolute"})
        )
        long["value"] = long["value"].astype(float)

        long = long[["year", "staff_type", "measure_type", "value"]]
        long = long.sort_values(["year", "staff_type", "measure_type"]).reset_index(
            drop=True
        )

        logger.info(
            f"Готово: {len(long)} строк, годы {long['year'].min()}–{long['year'].max()}"
        )
        return long
