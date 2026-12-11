# src/processors/ipc.py
import logging

import pandas as pd

from src.processors.base import BaseProcessor

logger = logging.getLogger(__name__)

MONTH_MAP: dict[str, int] = {
    "Январь": 1,
    "Февраль": 2,
    "Март": 3,
    "Апрель": 4,
    "Май": 5,
    "Июнь": 6,
    "Июль": 7,
    "Август": 8,
    "Сентябрь": 9,
    "Октябрь": 10,
    "Ноябрь": 11,
    "Декабрь": 12,
}


class IPCProcessor(BaseProcessor):
    """
    ИПЦ по г. Москве: к предыдущему месяцу и к декабрю предыдущего года.

    Выход: year (int), month (int), ipc_type (str), value (float, %) — 348 строк.
    """

    HEADER_ROW = 3
    N_MONTHS = 12
    DEC_MARKER = "в % к декабрю"

    @staticmethod
    def _clean_annual_value(series: pd.Series) -> pd.Series:
        """Чистка годового блока — как в ноутбуке (сноски '1)', запятая)."""
        return (
            series.astype(str)
            .str.strip()
            .str.replace(",", ".", regex=False)
            .str.replace(r"\d\)$", "", regex=True)
            .str.replace(r"[^\d.]", "", regex=True)
            .pipe(pd.to_numeric, errors="coerce")
        )

    @staticmethod
    def _to_year(series: pd.Series) -> pd.Series:
        return pd.to_numeric(series, errors="coerce").astype("Int64")

    def load_and_clean(self) -> pd.DataFrame:
        # 1. Чтение и переименование первой колонки
        raw = pd.read_excel(self.raw_path, header=self.HEADER_ROW)
        raw = raw.rename(columns={raw.columns[0]: "month"})
        raw["month"] = raw["month"].astype(str).str.strip()
        logger.info(f"Размер сырого датафрейма: {raw.shape}")

        # 2. Поиск строки-разделителя
        mask_header = raw["month"].str.contains(self.DEC_MARKER, case=False, na=False)
        if not mask_header.any():
            raise ValueError(f"Не найдена строка с маркером '{self.DEC_MARKER}'")
        header_index = raw[mask_header].index[0]

        # 3. Разделение блоков
        year_df = raw.loc[[header_index + 1]].copy()
        month_df = raw.iloc[: self.N_MONTHS].copy()
        logger.info(f"Месячный блок: {month_df.shape}, годовой блок: {year_df.shape}")

        # 4. wide → long: месячный блок (значения уже числовые)
        month_long = month_df.melt(
            id_vars=["month"], var_name="year", value_name="value"
        )
        month_long["value"] = pd.to_numeric(month_long["value"], errors="coerce")
        month_long["year"] = self._to_year(month_long["year"])
        month_long["ipc_type"] = "prev_month"

        # 5. wide → long: годовой блок (нужна чистка сносок)
        year_long = year_df.melt(id_vars=["month"], var_name="year", value_name="value")
        year_long["value"] = self._clean_annual_value(year_long["value"])
        year_long["year"] = self._to_year(year_long["year"])
        year_long["ipc_type"] = "prev_december"

        logger.info(
            f"После melt: prev_month={len(month_long)}, prev_december={len(year_long)}"
        )

        # 6. Объединение и отбрасывание пустых значений
        df = pd.concat([month_long, year_long], ignore_index=True)
        df = df.dropna(subset=["value", "year"]).reset_index(drop=True)
        logger.info(f"После dropna: {len(df)} строк")
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Финальная форма для таблицы `ipc`: year, month, ipc_type, value."""
        df = df.copy()

        # Русские названия месяцев → номера (в ноутбуке остаются строками для графиков)
        df["month"] = df["month"].map(MONTH_MAP)

        unknown = df.loc[df["month"].isna(), "ipc_type"].count()
        if unknown:
            logger.warning(f"Не распознано названий месяцев: {unknown}")

        df = df.dropna(subset=["month", "value", "year"]).reset_index(drop=True)

        df["year"] = df["year"].astype(int)
        df["month"] = df["month"].astype(int)
        df["value"] = df["value"].astype(float)

        df = df[["year", "month", "ipc_type", "value"]]
        df = df.sort_values(["year", "month", "ipc_type"]).reset_index(drop=True)

        logger.info(
            f"Готово: {len(df)} строк, годы {df['year'].min()}–{df['year'].max()}, "
            f"prev_month={(df['ipc_type'] == 'prev_month').sum()}, "
            f"prev_december={(df['ipc_type'] == 'prev_december').sum()}"
        )
        return df
