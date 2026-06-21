import streamlit as st
from datetime import date
import pandas as pd
from api_client import APIClient

# Page Access Guard
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

if role != "Administrator":
    st.error("Brak uprawnień. Ten pulpit zarządczy dostępny jest wyłącznie dla roli Administrator.")
    st.stop()

st.title("📈 Pulpit Zarządczy KPI")
st.markdown("Zintegrowany przegląd finansów, demografii klientów oraz zaangażowania operacyjnego pracowników.")
st.markdown("---")

# Sprawozdawcze filtry czasu
st.subheader("🗓️ Wybierz Okres Sprawozdawczy")
today = date.today()
first_day_of_month = date(today.year, today.month, 1)

col_d1, col_d2 = st.columns(2)
with col_d1:
    start_date = st.date_input("Od dnia*", value=first_day_of_month)
with col_d2:
    end_date = st.date_input("Do dnia*", value=today)

if start_date > end_date:
    st.error("Błąd: Data początkowa okresu nie może być późniejsza niż końcowa!")
    st.stop()

st.markdown("---")

# KPI downloads
with st.spinner("Pobieranie wskaźników finansowych z Oracle..."):
    financial_report = APIClient.get_financial_summary_report(str(start_date), str(end_date))

p_sale = 0.0
p_work = 0.0
k_supp = 0.0

if financial_report:
    for r in financial_report:
        cat = r["kategoria"].lower()
        val = r["suma"]
        if "sklep" in cat:
            p_sale = val
        elif "warsztat" in cat:
            p_work = val
        elif "dostaw" in cat:
            k_supp = val

# Display KPI metrics
st.subheader("📊 Kluczowe Wskaźniki Efektywności (KPI)")
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="Przychody ze Sprzedaży Sklepowej",
        value=f"{p_sale:,.2f} PLN",
        delta="Stan kasy stacjonarnej"
    )
with col2:
    st.metric(
        label="Przychody z Warsztatów",
        value=f"{p_work:,.2f} PLN",
        delta="Działalność edukacyjna"
    )
with col3:
    st.metric(
        label="Koszty Zakupów u Dostawców",
        value=f"-{k_supp:,.2f} PLN",
        delta="Odpływ kapitału",
        delta_color="inverse"
    )
with col4:
    net_balance = (p_sale + p_work) - k_supp
    st.metric(
        label="Wynik Finansowy (Zysk Brutto)",
        value=f"{net_balance:,.2f} PLN",
        delta="Suma przychodów - koszty"
    )

st.markdown("<br>", unsafe_allow_html=True)
col_g1, col_g2 = st.columns(2, gap="large")

# Graphic and statistics details
with col_g1:
    st.subheader("👥 Struktura Klientów Warsztatów")
    st.markdown("Struktura demograficzna uczestników zajęć w podziale na dorosłych oraz niepełnoletnich.")
    with st.spinner("Wczytywanie statystyk uczestników..."):
        cust_data = APIClient.get_customers_structure()
    
    if not cust_data:
        st.info("Brak wystarczających danych demograficznych w bazie.")
    else:
        df_cust = pd.DataFrame(cust_data)
        df_cust_pretty = df_cust.rename(columns={
            "typ_klienta": "Profil klienta",
            "liczba": "Liczba unikalnych osób"
        })
        st.bar_chart(df_cust_pretty, x="Profil klienta", y="Liczba unikalnych osób")
        st.dataframe(df_cust_pretty, use_container_width=True, hide_index=True)

with col_g2:
    st.subheader("🏅 Ranking Sprzedaży Pracowników")
    st.markdown("Całkowita wartość obrotów zrealizowanych przez poszczególnych sprzedawców w sklepie.")
    with st.spinner("Pobieranie zestawienia efektywności pracowników..."):
        eff_data = APIClient.get_employee_efficiency()
        
    if not eff_data:
        st.info("Brak transakcji przypisanych do pracowników w wybranym okresie.")
    else:
        df_eff = pd.DataFrame(eff_data)
        df_eff_pretty = df_eff.rename(columns={
            "pracownik": "Sprzedawca",
            "suma_obrotu": "Suma sprzedaży (PLN)"
        })
        st.bar_chart(df_eff_pretty, x="Sprzedawca", y="Suma sprzedaży (PLN)")
        st.dataframe(df_eff_pretty, use_container_width=True, hide_index=True)
