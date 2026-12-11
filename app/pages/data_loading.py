import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st

from app.pipeline import DATASETS, load_status, refresh
from app.service import get_dataset_counts

st.title("Мосстат: сервис статистики Москвы")

# Обновление данных
st.subheader("Обновление данных")
prefer_site = st.checkbox(
    "Скачивать с сайта Мосстата",
    value=True,
    help="При недоступности сайта автоматически берём кэш из data/raw (fallback).",
)

if st.button("Обновить все наборы", type="primary"):
    progress = st.progress(0.0, text="Старт…")
    for i, name in enumerate(DATASETS, start=1):
        progress.progress(i / len(DATASETS), text=f"Обновление: {name}")
        refresh(name, prefer_site=prefer_site)
    progress.empty()
    st.rerun()  # метрики и журнал ниже пересчитаются свежими

with st.expander("Обновить отдельный набор"):
    name = st.selectbox("Набор", list(DATASETS))
    if st.button(f"Обновить {name}"):
        refresh(name, prefer_site=prefer_site)
        st.rerun()

# Объём данных
st.subheader("Объём данных в БД")
counts = get_dataset_counts()
cols = st.columns(len(counts))
for col, (name, n) in zip(cols, counts.items()):
    col.metric(name, f"{n:,}".replace(",", " "))

# Единственная таблица состояния — журнал загрузок
st.subheader("Состояние загрузок")
status = load_status()
if status.empty:
    st.info("Журнал пуст — выполните первое обновление.")
else:
    st.dataframe(status, width="stretch", hide_index=True)

    failed = status[status["status"] != "success"]
    if not failed.empty:
        details = "; ".join(
            f"{r.indicator_code}: {r.error_message}" for r in failed.itertuples()
        )
        st.error(f"Неуспешные загрузки — {details}")

    cached = status[status["source"] == "cached"]
    if not cached.empty:
        names = ", ".join(cached["indicator_code"])
        st.warning(f"Сайт был недоступен, последние данные взяты из кэша: {names}.")
