import streamlit as st
from api_client import APIClient

# Page Access Guard - Magazynier and Administrator only
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

if role not in ["Magazynier", "Administrator"]:
    st.error("Brak uprawnień. Ta strona dostępna jest wyłącznie dla roli Magazynier oraz Administrator.")
    st.stop()

st.title("📦 Dostawy i Zaopatrzenie Magazynu")
st.markdown("Monitoruj oraz przyjmuj dostawy zewnętrzne od zakontraktowanych artystów i fabryk plastycznych.")
st.markdown("---")

# Fetch all deliveries from backend
with st.spinner("Pobieranie zamówień dostaw z bazy danych..."):
    response = APIClient.request("GET", "/deliveries")
    if response.status_code == 200:
        deliveries = response.json()
    else:
        deliveries = []
        st.error(f"Nie udało się wczytać listy dostaw. Kod błędu: {response.status_code}")

# Filter deliveries into pending and received
pending_deliveries = [d for d in deliveries if d["status"] != "przyjęte"]
accepted_deliveries = [d for d in deliveries if d["status"] == "przyjęte"]

# Left-Right Split for layout: Process intakes (Left) vs list tables (Right)
col_left, col_right = st.columns([1.2, 1.8], gap="large")

with col_left:
    st.subheader("📥 Przyjęcie dostawy na Magazyn")
    st.markdown("Zatwierdzanie dostawy aktywuje procedurę PL/SQL `proc_przyjmij_dostawe` w Oracle, automatycznie aktualizując fizyczne stany magazynowe produktów.")
    
    with st.container(border=True):
        if not pending_deliveries:
            st.success("🎉 Wszystkie zamówienia dostaw zostały pomyślnie przyjęte! Brak zaległych dostaw.")
            delivery_id = st.number_input("Wprowadź ID dostawy ręcznie:", min_value=1, step=1, value=None)
            submitted_accept = st.button("✅ Przyjmij dostawę", disabled=(delivery_id is None), use_container_width=True)
        else:
            # Dropdown choice for pending deliveries ensures perfect UX
            delivery_options = {
                d["id"]: f"Dostawa #{d['id']} — Wartość: {d['wartosc_laczna']:.2f} PLN ({d['data'] or 'Brak daty'})"
                for d in pending_deliveries
            }
            
            selected_delivery_id = st.selectbox(
                "Wybierz oczekującą dostawę:",
                options=list(delivery_options.keys()),
                format_func=lambda x: delivery_options[x]
            )
            
            # Allow manual override too
            manual_override = st.checkbox("Wprowadź ID dostawy ręcznie (override)")
            if manual_override:
                delivery_id = st.number_input("Wpisz dokładne ID dostawy:", min_value=1, step=1, value=int(selected_delivery_id))
            else:
                delivery_id = selected_delivery_id
                
            submitted_accept = st.button("✅ Przyjmij na Magazyn i Zwiększ Stan", type="primary", use_container_width=True)
            
        if submitted_accept and delivery_id is not None:
            with st.spinner("Uruchamianie transakcji magazynowej w Oracle..."):
                res = APIClient.request("POST", f"/deliveries/{int(delivery_id)}/accept")
                if res.status_code == 200:
                    result = res.json()
                    st.success(f"🏆 Pomyślnie przyjęto i zewidencjonowano dostawę towarów!")
                    st.info(f"**ID Dostawy:** #{result['id_zamowienia_dostaw']} | **Status:** `{result['status']}`")
                    st.balloons()
                    st.rerun()
                else:
                    try:
                        err_msg = res.json().get("detail", "Błąd przyjmowania")
                    except Exception:
                        err_msg = res.text
                    st.error(f"❌ Odmowa przyjęcia dostawy: {err_msg}")

with col_right:
    st.subheader("📋 Rejestr Zamówień Dostaw")
    
    tab_pend, tab_acc = st.tabs([f"🔴 Oczekujące ({len(pending_deliveries)})", f"🟢 Przyjęte ({len(accepted_deliveries)})"])
    
    with tab_pend:
        if not pending_deliveries:
            st.info("Brak oczekujących dostaw towarów.")
        else:
            pend_df = []
            for d in pending_deliveries:
                pend_df.append({
                    "ID Dostawy": d["id"],
                    "Data Zlecenia": d["data"][:-10].replace("T", " ") if d["data"] else "N/A", # Format date nicely
                    "Wartość Łączna": f"{d['wartosc_laczna']:.2f} PLN",
                    "Status": d["status"].upper()
                })
            st.dataframe(pend_df, use_container_width=True, hide_index=True)
            
    with tab_acc:
        if not accepted_deliveries:
            st.info("Brak przyjętych dostaw w rejestrze.")
        else:
            acc_df = []
            for d in accepted_deliveries:
                acc_df.append({
                    "ID Dostawy": d["id"],
                    "Data Przyjęcia": d["data"][:-10].replace("T", " ") if d["data"] else "N/A",
                    "Wartość Łączna": f"{d['wartosc_laczna']:.2f} PLN",
                    "Status": d["status"].upper()
                })
            st.dataframe(acc_df, use_container_width=True, hide_index=True)
