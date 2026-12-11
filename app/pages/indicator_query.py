import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import streamlit as st

from app import service

st.title("Запрос показателя")

dataset = st.sidebar.radio(
    "Показатель",
    ["Медицинские кадры", "ИПЦ", "Доходы и расходы", "Бедность", "Заболеваемость"],
)

if dataset == "Медицинские кадры":
    years = sorted(service.get_medical_staff()["year"].unique(), reverse=True)
    year = st.selectbox("Год", years)
    st.info(service.answer_medical_staff(year))
    st.dataframe(service.get_medical_staff(year), width="stretch", hide_index=True)

elif dataset == "ИПЦ":
    years = sorted(service.get_ipc()["year"].unique(), reverse=True)
    c1, c2 = st.columns(2)
    year = c1.selectbox("Год", years)
    ipc_type = c2.selectbox(
        "Тип",
        ["prev_month", "prev_december"],
        format_func=lambda t: (
            "к предыдущему месяцу"
            if t == "prev_month"
            else "к декабрю предыдущего года"
        ),
    )
    st.dataframe(
        service.get_ipc(year=year, ipc_type=ipc_type),
        width="stretch",
        hide_index=True,
    )

elif dataset == "Доходы и расходы":
    ind = service.get_indicators()
    ind = ind[ind["category"] == "income"]
    names = ind.set_index("code")["name"]
    code = st.selectbox("Показатель", ind["code"], format_func=lambda c: names[c])
    st.dataframe(
        service.get_fact_yearly(code=code),
        width="stretch",
        hide_index=True,
    )

elif dataset == "Бедность":
    df = service.get_fact_yearly(code="poverty_rate")
    year = st.selectbox("Год", sorted(df["year"].unique(), reverse=True))
    row = df[df["year"] == year].iloc[0]
    st.metric(
        "Доля населения ниже границы бедности",
        f"{row['value']:.1f} %",
        delta="предварительные данные" if row["is_preliminary"] else None,
    )
    st.dataframe(df, width="stretch", hide_index=True)

else:  # Заболеваемость
    years = sorted(service.get_disease()["year"].unique(), reverse=True)
    c1, c2 = st.columns(2)
    year = c1.selectbox("Год", years)
    measure = c2.selectbox(
        "Мера",
        ["absolute", "per_1000"],
        format_func=lambda m: (
            "абсолютные числа" if m == "absolute" else "на 1 000 населения"
        ),
    )
    st.dataframe(
        service.get_disease(year=year, measure_type=measure),
        width="stretch",
        hide_index=True,
    )
