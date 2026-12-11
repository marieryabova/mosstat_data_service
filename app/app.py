import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

st.set_page_config(page_title="Мосстат — сервис данных", layout="wide")

pg = st.navigation(
    [
        st.Page("pages/data_loading.py", title="Загрузка и статус", default=True),
        st.Page("pages/indicator_query.py", title="Запрос показателя"),
        st.Page("pages/table_browser.py", title="Просмотр таблиц"),
    ]
)
pg.run()
