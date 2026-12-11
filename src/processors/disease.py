import logging
import re

import numpy as np
import pandas as pd

from src.processors.base import BaseProcessor

logger = logging.getLogger(__name__)

YEAR_RE = re.compile(r"^\s*(20\d{2})")


class DiseaseProcessor(BaseProcessor):
    """
    Заболеваемость по классам болезней (г. Москва, 2020–2024).

    Выход: disease_class, year, measure_type, value — 169 строк.
    """

    PER_1000_MARKER = "На 1 000 человек"

    @staticmethod
    def _detect_header_row(raw: pd.DataFrame) -> int:
        best_idx, best_count = 0, 0
        for idx, row in raw.iterrows():
            cnt = sum(bool(YEAR_RE.match(str(v))) for v in row)
            if cnt > best_count:
                best_idx, best_count = idx, cnt
        if best_count < 2:
            raise ValueError("Не найдена строка заголовков с годами")
        return best_idx

    @staticmethod
    def _clean_label(series: pd.Series) -> pd.Series:
        return (
            series.astype(str)
            .str.replace("\n", " ", regex=False)
            .str.replace(r"\s+", " ", regex=True)
            .str.replace(r"\s*\d+\)$", "", regex=True)  # сноски '1)', '2)'
            .str.strip()
        )

    @staticmethod
    def _clean_value(series: pd.Series) -> pd.Series:
        return (
            series.astype(str)
            .str.strip()
            .replace({"х": np.nan, "x": np.nan, "nan": np.nan})
            .pipe(pd.to_numeric, errors="coerce")
        )

    def load_and_clean(self) -> pd.DataFrame:
        raw = pd.read_excel(self.raw_path, header=None)
        h = self._detect_header_row(raw)
        cols = raw.iloc[h].tolist()
        logger.info(f"Строка заголовков: {h}")

        body = raw.iloc[h + 1 :].copy()
        body.columns = range(len(cols))

        year_map = {
            pos: int(YEAR_RE.match(str(cols[pos])).group(1))
            for pos in range(len(cols))
            if YEAR_RE.match(str(cols[pos]))
        }
        body = body.rename(columns={0: "label", **year_map})
        year_cols = sorted(year_map.values())
        logger.info(f"Годы: {year_cols}")

        # Отбрасываем строки без метки (итоговые/пустые)
        body = body[body["label"].notna()]
        body["label"] = self._clean_label(body["label"])
        body = body[body["label"].str.len() > 0]

        # Разделение блоков по маркеру 'На 1 000 человек'
        mask = body["label"].str.contains(self.PER_1000_MARKER, case=False, na=False)
        if not mask.any():
            raise ValueError(f"Не найден маркер блока '{self.PER_1000_MARKER}'")
        split_idx = body[mask].index[0]

        abs_part = body.loc[: split_idx - 1]
        per_part = body.loc[split_idx + 1 :]

        frames = []
        for part, measure in ((abs_part, "absolute"), (per_part, "per_1000")):
            sub = part.melt(
                id_vars=["label"],
                value_vars=year_cols,
                var_name="year",
                value_name="value",
            )
            sub["measure_type"] = measure
            frames.append(sub)

        long = pd.concat(frames, ignore_index=True)
        long["value"] = self._clean_value(long["value"])
        long = long.dropna(subset=["value"]).reset_index(drop=True)
        long["year"] = long["year"].astype(int)

        logger.info(
            f"После melt: absolute={(long['measure_type'] == 'absolute').sum()}, "
            f"per_1000={(long['measure_type'] == 'per_1000').sum()}"
        )
        return long

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df = df.rename(columns={"label": "disease_class"})
        df["value"] = df["value"].astype(float)

        df = df[["disease_class", "year", "measure_type", "value"]]
        df = df.drop_duplicates(
            subset=["disease_class", "year", "measure_type"], keep="last"
        )
        df = df.sort_values(["disease_class", "year", "measure_type"]).reset_index(
            drop=True
        )

        logger.info(
            f"Готово: {len(df)} строк, классов {df['disease_class'].nunique()}, "
            f"годы {df['year'].min()}–{df['year'].max()}"
        )
        return df
