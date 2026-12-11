import logging

import pandas as pd

from src.processors.base import BaseProcessor

logger = logging.getLogger(__name__)


class IncomeProcessor(BaseProcessor):
    """
    Доходы, расходы и сбережения населения г. Москвы (2014–2024).

    Выход: year (int), indicator_code (str), value (float) — 88 строк.
    """

    HEADER_ROW = 2
    N_METRICS = 8
    TOTAL_CODES = {"income_total", "expenses_total"}
    MLRD_DIVISOR = 1e6  # тыс. руб → млрд руб

    @staticmethod
    def _classify(metric: str) -> str | None:
        """Русское название → код indicator. Порядок правил важен."""
        s = str(metric).lower()
        is_index = "в %" in s
        is_per_capita = "на душу населения" in s
        is_income = "доходы" in s
        is_expense = "расходы" in s

        if "реальные располагаемые" in s:
            return "real_disposable_income_index"
        if "реальные" in s and is_income:
            return "real_income_index"
        if is_index and is_per_capita and is_income:
            return "income_per_capita_index"
        if is_index and is_per_capita and is_expense:
            return "expenses_per_capita_index"
        if is_per_capita and is_income:
            return "income_per_capita"
        if is_per_capita and is_expense:
            return "expenses_per_capita"
        if is_income:
            return "income_total"
        if is_expense:
            return "expenses_total"
        return None

    def load_and_clean(self) -> pd.DataFrame:
        # 1. Чтение
        raw = pd.read_excel(self.raw_path, header=self.HEADER_ROW)
        logger.info(f"Размер сырого датафрейма: {raw.shape}")

        # 2. Чистка имён колонок: '20242)' → '2024'
        raw.columns = raw.columns.astype(str)
        raw.columns = raw.columns.str.replace("2)", "", regex=False).str.strip()
        raw = raw.rename(columns={"Показатели": "metric"})

        if "metric" not in raw.columns:
            raise ValueError(
                f"Не найдена колонка 'Показатели'. Колонки: {list(raw.columns)}"
            )

        # 3. Только 8 содержательных строк (ниже пустая строка и сноски)
        raw = raw.iloc[: self.N_METRICS]

        # 4. wide → long
        long = raw.melt(id_vars=["metric"], var_name="year", value_name="value")
        long["year"] = pd.to_numeric(long["year"], errors="coerce").astype("Int64")
        long["value"] = pd.to_numeric(long["value"], errors="coerce")

        # 5. Чистка названий показателей
        long["metric"] = (
            long["metric"]
            .astype(str)
            .str.replace("1)", "", regex=False)
            .str.replace("2)", "", regex=False)
            .str.replace("3)", "", regex=False)
            .str.replace("\n", " ", regex=False)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

        logger.info(f"После melt: {len(long)} строк")
        return long

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["indicator_code"] = df["metric"].map(self._classify)

        unknown = df.loc[df["indicator_code"].isna(), "metric"].unique()
        if len(unknown):
            logger.warning(f"Не распознаны показатели: {list(unknown)}")

        df = df.dropna(subset=["indicator_code", "year", "value"]).reset_index(
            drop=True
        )

        # тыс. руб → млрд руб только для итогов
        mask_total = df["indicator_code"].isin(self.TOTAL_CODES)
        df.loc[mask_total, "value"] = df.loc[mask_total, "value"] / self.MLRD_DIVISOR

        df["year"] = df["year"].astype(int)
        df["value"] = df["value"].astype(float)

        df = df[["year", "indicator_code", "value"]]
        df = df.sort_values(["year", "indicator_code"]).reset_index(drop=True)

        n_codes = df["indicator_code"].nunique()
        if n_codes != self.N_METRICS:
            logger.warning(
                f"Ожидалось {self.N_METRICS} показателей, получено {n_codes}"
            )

        logger.info(
            f"Готово: {len(df)} строк, годы {df['year'].min()}–{df['year'].max()}, "
            f"показателей {n_codes}"
        )
        return df
