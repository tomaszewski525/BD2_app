import streamlit as st
import pandas as pd
from datetime import date, timedelta
from api_client import APIClient

# Page Access Guard
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

st.title("📋 Raporty Operacyjne")
st.markdown("Widoki analityczno-operacyjne przeznaczone do kontroli bieżącej działalności sklepu i warsztatów.")
st.markdown("---")

# Dynamiczne weryfikowanie widoczności zakładek
visible_tabs = []
if role == "Sprzedawca" or role == "Administrator":
    visible_tabs.append("🛒 Moja Sprzedaż")
if role == "Magazynier" or role == "Administrator":
    visible_tabs.append("🚨 Alerty Magazynowe")
if role == "Koordynator" or role == "Koordynator warsztatów" or role == "Administrator":
    visible_tabs.append("🎭 Obłożenie Warsztatów")

if not visible_tabs:
    st.warning("Brak skonfigurowanych raportów operacyjnych przypisanych do Twojej roli.")
    st.stop()

tabs = st.tabs(visible_tabs)

for i, tab_name in enumerate(visible_tabs):
    with tabs[i]:
        if "Moja Sprzedaż" in tab_name:
            st.subheader("🛒 Moje Transakcje Sprzedażowe")
            st.markdown("Statystyki obrotów dla zrealizowanych zamówień sklepowych oraz warsztatowych.")
            
            # Filtry daty dla sekcji Moja Sprzedaż
            col1, col2 = st.columns(2)
            with col1:
                s_date = st.date_input("Od dnia", value=date.today() - timedelta(days=30), key="sales_start_date_field")
            with col2:
                e_date = st.date_input("Do dnia", value=date.today(), key="sales_end_date_field")
                
            if s_date > e_date:
                st.error("Data początkowa nie może być późniejsza niż końcowa!")
            else:
                with st.spinner("Pobieranie historii sprzedaży personelu..."):
                    sales_data = APIClient.get_sales_report(str(s_date), str(e_date))
                    
                if not sales_data:
                    st.info("Brak zrealizowanych zamówień we wskazanym okresie.")
                else:
                    df_sales = pd.DataFrame(sales_data)
                    df_sales_pretty = df_sales.rename(columns={
                        "typ_zamowienia": "Typ zamówienia",
                        "metoda_platnosci": "Metoda płatności",
                        "status": "Status realizacji",
                        "liczba_zamowien": "Liczba transakcji",
                        "suma_kwot": "Suma obrotu (PLN)",
                        "srednia_wartosc": "Średnia wartość zamówienia (PLN)"
                    })
                    st.dataframe(df_sales_pretty, use_container_width=True, hide_index=True)
                    
                    st.markdown("#### Obrót wg Metod Płatności")
                    st.bar_chart(df_sales_pretty, x="Metoda płatności", y="Suma obrotu (PLN)")

        elif "Alerty Magazynowe" in tab_name:
            st.subheader("🚨 Alerty Krytycznych Braków Magazynowych")
            st.markdown("Produkty, których stan magazynowy spadł poniżej zdefiniowanego poziomu minimalnego.")
            
            with st.spinner("Pobieranie alertów magazynowych..."):
                alerts_data = APIClient.get_warehouse_alerts()
                
            if not alerts_data:
                st.success("✅ Wszytkie stany magazynowe są w normie! Brak produktów poniżej limitu minimalnego.")
            else:
                df_alerts = pd.DataFrame(alerts_data)
                df_alerts_pretty = df_alerts.rename(columns={
                    "id_produkt": "ID Produktu",
                    "nazwa_produktu": "Nazwa produktu",
                    "kod_sku": "Kod SKU",
                    "ilosc_dostepna": "Bieżąca ilość",
                    "min_ilosc": "Stan minimalny",
                    "max_ilosc": "Stan maksymalny"
                })
                
                # Highlight low stock items in red using Pandas styling
                def highlight_critical(row):
                    # Red highlight styling rule
                    return ["background-color: #ffe5e5; color: #b30000; font-weight: bold" for _ in row]
                
                styled_df = df_alerts_pretty.style.apply(highlight_critical, axis=1)
                st.dataframe(styled_df, use_container_width=True, hide_index=True)
                
                st.markdown("---")
                st.metric("Liczba produktów wymagających uzupełnienia zapasów", len(df_alerts), delta_color="inverse")

        elif "Obłożenie Warsztatów" in tab_name:
            st.subheader("🎭 Frekwencja i Obłożenie Grup Warsztatowych")
            st.markdown("Poziom zapisanych uczestników w stosunku do zdefiniowanych limitów miejsc.")
            
            with st.spinner("Pobieranie sprawozdań frekwencji..."):
                occupancy_data = APIClient.get_workshop_occupancy_report()
                
            if not occupancy_data:
                st.info("Brak zdefiniowanych grup zajęciowych.")
            else:
                df_occ = pd.DataFrame(occupancy_data)
                df_occ_pretty = df_occ.rename(columns={
                    "id_grupy": "ID Grupy",
                    "nazwa_grupy": "Nazwa Grupy",
                    "id_warsztatu": "ID Warsztatu",
                    "nazwa_warsztatu": "Warsztat",
                    "max_uczestnikow": "Limit miejsc",
                    "liczba_zapisanych": "Zapisani uczestnicy",
                    "procent_oblozenia": "Stopień obłożenia (%)"
                })
                st.dataframe(df_occ_pretty, use_container_width=True, hide_index=True)
                
                st.markdown("#### Stopień Zapełnienia Miejsc w Grupach")
                st.bar_chart(df_occ_pretty, x="Nazwa Grupy", y="Stopień obłożenia (%)")
