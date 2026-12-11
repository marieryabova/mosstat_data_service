import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st

from app.service import TABLES, get_table

st.title("Просмотр таблиц БД")

name = st.selectbox("Таблица", sorted(TABLES))
limit = st.slider("Лимит строк", 10, 500, 100)

df = get_table(name, limit=limit)
st.caption(f"Строк в выборке: {len(df)}")
st.dataframe(df, width="stretch", hide_index=True)

st.download_button(
    "Скачать CSV",
    df.to_csv(index=False).encode("utf-8"),
    file_name=f"{name}.csv",
    mime="text/csv",
)
