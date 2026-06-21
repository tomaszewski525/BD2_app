import streamlit as st
import pandas as pd
from datetime import date
from api_client import APIClient

# Page Access Guard
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

# Access Rights definition
ALLOWED_ROLES = ["Sprzedawca", "Magazynier", "Koordynator warsztatów", "Administrator"]
if role not in ALLOWED_ROLES:
    st.error("Brak uprawnień. Ta strona dostępna jest dla ról: Sprzedawca, Magazynier, Koordynator warsztatów oraz Administrator.")
    st.stop()

write_roles = ["Koordynator warsztatów", "Administrator"]
has_write_access = role in write_roles

st.title("🎭 Zarządzanie Harmonogramem i Warsztatami")
st.markdown("Kompleksowe zarządzanie słownikami dydaktycznymi, planowaniem cykli, edycji oraz przydziałów grup.")
st.markdown("---")

tab1, tab2, tab3, tab4 = st.tabs([
    "🛠️ 1. Katalog Warsztatów", 
    "🔄 2. Cykle i Harmonogramy", 
    "📅 3. Edycje i Spotkania", 
    "👥 4. Grupy Zajęciowe"
])

# Helpers for loading reference dictionaries to avoid duplicate HTTP requests
@st.cache_data(ttl=5)
def load_workshops():
    try:
        return APIClient.get_workshops()
    except Exception:
        return []

@st.cache_data(ttl=5)
def load_cycles():
    try:
        return APIClient.get_cycles()
    except Exception:
        return []

@st.cache_data(ttl=5)
def load_instructors():
    try:
        return APIClient.get_instructors()
    except Exception:
        return []

workshops = load_workshops()
cycles = load_cycles()
instructors = load_instructors()

# --- TAB 1: DEFINICJE WARSZTATÓW ---
with tab1:
    st.subheader("Planowane i Aktywne Warsztaty")
    if not workshops:
        st.info("Brak zdefiniowanych warsztatów w systemie.")
    else:
        df_w = pd.DataFrame(workshops)
        # Re-arrange column labels for better Polish professional presentation
        df_w_pretty = df_w.rename(columns={
            "id": "ID",
            "nazwa": "Nazwa Warsztatu",
            "opis": "Program / Opis",
            "poziom_trudnosci": "Poziom Trudności",
            "czas_trwania_min": "Czas (min)",
            "max_uczestnikow": "Limit Miejsc",
            "cena_uczestnika": "Cena za osobę (PLN)"
        })
        st.dataframe(df_w_pretty, use_container_width=True, hide_index=True)
         
    # Form to create a new workshop definition if user is coordinator or admin
    if has_write_access:
        st.markdown("---")
        st.subheader("➕ Nowy Szablon Warsztatów")
        st.markdown("Utwórz nową definicję kursu/warsztatów, aby móc go planować w przyszłości.")
        with st.form("create_workshop_form"):
            col1, col2 = st.columns(2)
            with col1:
                nazwa = st.text_input("Nazwa Warsztatu*", placeholder="np. Malarstwo Akrylowe od Podstaw")
                opis = st.text_area("Syllabus / Opis programowy", placeholder="Zakres zajęć, technologia, materiały...")
                poziom = st.selectbox("Poziom Trudności", ["Początkujący", "Średni", "Zaawansowany"])
            with col2:
                czas = st.number_input("Czas trwania (minut)*", min_value=30, max_value=600, value=120)
                max_ucz = st.number_input("Maksymalna liczba uczestników*", min_value=1, max_value=100, value=15)
                cena = st.number_input("Cena biletu wstępu (PLN)*", min_value=1.0, value=99.0, step=10.0)
                
            submitted = st.form_submit_button("💾 Dodaj definicję warsztatu do bazy", type="primary")
            if submitted:
                if not nazwa.strip():
                    st.error("Wpisz unikalną nazwę warsztatu!")
                else:
                    payload = {
                        "nazwa": nazwa.strip(),
                        "opis": opis.strip() if opis else None,
                        "poziom_trudnosci": poziom,
                        "czas_trwania_min": int(czas),
                        "max_uczestnikow": int(max_ucz),
                        "cena_uczestnika": float(cena)
                    }
                    result = APIClient.create_workshop(payload)
                    if result:
                        st.success(f"Pomyślnie dodano szablon warsztatu: '{result['nazwa']}' (ID: {result['id']})")
                        st.cache_data.clear()
                        st.rerun()

# --- TAB 2: CYKLE HARMONOGRAMÓW ---
with tab2:
    st.subheader("Cykliczne Serie Warsztatów")
    if not cycles:
        st.info("Brak zaplanowanych cykli harmonogramów.")
    else:
        df_c = pd.DataFrame(cycles)
        df_c_pretty = df_c.rename(columns={
            "id": "ID Cyklu",
            "czestotliwosc": "Częstotliwość",
            "data_rozpoczecia": "Data rozpoczęcia",
            "data_zakonczenia": "Data zakończenia",
            "dzien_tygodnia": "Dzień tygodnia",
            "id_warsztat": "ID Warsztatu Bazowego"
        })
        st.dataframe(df_c_pretty, use_container_width=True, hide_index=True)
         
    if has_write_access:
        if not workshops:
            st.warning("Nie można zaplanować cyklu. Najpierw utwórz szablon warsztatu w zakładce obok.")
        else:
            st.markdown("---")
            st.subheader("➕ Zaplanuj Nowy Cykl Spotkań cyklicznych")
            with st.form("create_cycle_form"):
                col1, col2 = st.columns(2)
                with col1:
                    id_w_selected = st.selectbox(
                        "Wybierz Warsztat Bazowy*", 
                        [w["id"] for w in workshops], 
                        format_func=lambda x: f"ID {x}: {next(w['nazwa'] for w in workshops if w['id'] == x)}"
                    )
                    czestotliwosc = st.selectbox("Częstotliwość cyklu*", ["Jednorazowe", "Co tydzień", "Co dwa tygodnie", "Miesięcznie"])
                with col2:
                    data_rozp = st.date_input("Data rozpoczęcia cyklu*")
                    data_zak = st.date_input("Data zakończenia (Opcjonalnie)", value=None)
                    dzien_tyg = st.selectbox("Dzień tygodnia rygoru", ["Nie dotyczy", "Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek", "Sobota", "Niedziela"])
                    
                submitted_cycle = st.form_submit_button("📅 Zaplanuj Cykl w Harmonogramie", type="primary")
                if submitted_cycle:
                    payload = {
                        "id_warsztat": int(id_w_selected),
                        "czestotliwosc": czestotliwosc,
                        "data_rozpoczecia": data_rozp.isoformat(),
                        "data_zakonczenia": data_zak.isoformat() if data_zak else None,
                        "dzien_tygodnia": dzien_tyg if dzien_tyg != "Nie dotyczy" else None
                    }
                    response = APIClient.request("POST", "/workshops/cycles", json=payload)
                    if response.status_code == 201:
                        st.success("Plan cyklu został pomyślnie zapisany w bazie danych Oracle!")
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        try:
                            err_msg = response.json().get("detail", "Błąd zapisu")
                        except Exception:
                            err_msg = response.text
                        st.error(f"Nie udało się zarejestrować cyklu: {err_msg}")

# --- TAB 3: EDYCJE (SPOTKANIA) ---
with tab3:
    st.subheader("Harmonogram Spotkań / Pojedynczych Edycji")
    st.markdown("Zarządzaj rezerwacją materiałów przed zajęciami oraz realizuj zamknięcie rozliczeniowe zajęć.")

    with st.spinner("Wczytywanie edycji..."):
        editions = APIClient.get_editions()
        
    if not editions:
        st.info("Brak zaplanowanych spotkań edycyjnych w bazie.")
    else:
        # Render clean list of editions
        ed_df = []
        for ed in editions:
            ed_df.append({
                "ID Edycji": ed["id"],
                "Zajęcia nr": ed["numer_zajec"],
                "Bieżący Status": ed["status"].upper(),
                "ID Cyklu": ed["id_cykl_warsztatow"],
                "ID Warsztatu": ed["id_warsztat"]
            })
        st.dataframe(ed_df, use_container_width=True, hide_index=True)
        
    # Actions for Coordinator & Admin
    if has_write_access:
        # 1. Create a single edition form
        st.markdown("---")
        col_ed_left, col_ed_right = st.columns([1.5, 1.5], gap="large")
        
        with col_ed_left:
            st.subheader("📅 Dodaj Pojedyncze Spotkanie (Edycję)")
            st.markdown("Spowoduje to utworzenie powiązanego wpisu dla konkretnego numeru lekcji.")
            if not cycles:
                st.warning("Najpierw musisz zaplanować chociaż jeden cykl warsztatów.")
            else:
                with st.form("create_edition_form"):
                    id_cycle_selected = st.selectbox(
                        "Wybierz Cykl Warsztatów*",
                        [c["id"] for c in cycles],
                        format_func=lambda x: f"Cykl #{x} (Warsztat ID {next((c['id_warsztat'] for c in cycles if c['id'] == x), '?')})"
                    )
                    num_zajec = st.number_input("Numer lekcji / zajęć*", min_value=1, value=1, step=1)
                    status_ed = st.selectbox("Status początkowy", ["planowane", "potwierdzone", "zakończone"])
                    
                    submitted_ed = st.form_submit_button("➕ Dodaj spotkanie (Edycję)")
                    if submitted_ed:
                        payload_ed = {
                            "numer_zajec": int(num_zajec),
                            "status": status_ed,
                            "id_cykl_warsztatow": int(id_cycle_selected)
                        }
                        res_ed = APIClient.request("POST", "/workshops/editions", json=payload_ed)
                        if res_ed.status_code == 201:
                            st.success("Dodano pojedynczą edycję pomyślnie!")
                            st.rerun()
                        else:
                            try:
                                err = res_ed.json().get("detail", "Błąd zapisu")
                            except Exception:
                                err = res_ed.text
                            st.error(f"Odrzucono: {err}")
                            
        with col_ed_right:
            st.subheader("⚡ Wywołaj Operacji Bazowe w Oracle")
            st.markdown("Użyj poniższych procedur PL/SQL do przetwarzania stanów magazynowych na potrzeby spotkania.")
            
            if not editions:
                st.info("Brak aktywnych edycji do modyfikacji.")
            else:
                target_ed_id = st.selectbox(
                    "Wybierz Edycję do przetworzenia*",
                    options=[ed["id"] for ed in editions],
                    format_func=lambda x: f"Spotkanie ID #{x} (Lekcja: {next((e['numer_zajec'] for e in editions if e['id'] == x), '?')}) — {next((e['status'].upper() for e in editions if e['id'] == x), '?')}"
                )
                
                c_act1, c_act2 = st.columns(2)
                with c_act1:
                    # Reserve button
                    if st.button("🔒 Rezerwuj Materiały", use_container_width=True, help="Uruchamia procedurę PL/SQL 'proc_zarezerwuj_materialy'"):
                        with st.spinner("Uruchamianie procedury rezerwacji w bazie Oracle..."):
                            res = APIClient.reserve_materials(int(target_ed_id))
                            if res["status"] == 200:
                                st.toast("Katalog materiałów zarezerwowany!", icon="✅")
                                st.success(res["data"]["message"])
                                st.rerun()
                            else:
                                err_msg = res["data"]
                                if isinstance(err_msg, dict) and "detail" in err_msg:
                                    err_msg = err_msg["detail"]
                                st.error(f"❌ Odmowa rezerwacji: {err_msg}")
                                
                with c_act2:
                    # Finish button
                    if st.button("🏁 Zakończ Edycję", type="primary", use_container_width=True, help="Uruchamia 'proc_zakoncz_edycje' i odpisuje stan magazynowy"):
                        with st.spinner("Kończenie edycji w bazie Oracle..."):
                            res = APIClient.finish_edition(int(target_ed_id))
                            if res["status"] == 200:
                                st.toast("Edycja sfinalizowana pomyślnie!", icon="🏆")
                                st.success(res["data"]["message"])
                                st.rerun()
                            else:
                                err_msg = res["data"]
                                if isinstance(err_msg, dict) and "detail" in err_msg:
                                    err_msg = err_msg["detail"]
                                st.error(f"❌ Błąd finalizacji: {err_msg}")

# --- TAB 4: GRUPY ZAJĘCIOWE ---
with tab4:
    st.subheader("Fizyczne Grupy Projektowe")
    st.markdown("Zestawienie grup, przypisanych mentorów oraz obciążenia dydaktycznego (liczba uczniów).")
    
    with st.spinner("Wczytywanie grup..."):
        groups = APIClient.get_groups()
        
    if not groups:
        st.info("Brak zdefiniowanych grup zajęciowych w systemie.")
    else:
        grp_data = []
        for g in groups:
            # Join cycle base and mentor details
            mentor_text = "Brak opiekuna"
            if instructors:
                inst_ref = next((ins for ins in instructors if ins["id"] == g["id_opiekun"]), None)
                if inst_ref:
                    mentor_text = f"{inst_ref['imie']} {inst_ref['nazwisko']}"
                    
            grp_data.append({
                "ID Grupy": g["id"],
                "Nazwa Grupy": g["nazwa"],
                "Opiekun / Mentor": mentor_text,
                "Liczba Zapisanych": g["liczba_zapisanych"],
                "ID Harmonogramu Cyklu": g["id_cykl_warsztatow"]
            })
            
        st.dataframe(grp_data, use_container_width=True, hide_index=True)
        
    if has_write_access:
        st.markdown("---")
        st.subheader("➕ Przydziel Nową Grupę Zajęciową")
        st.markdown("Utwórz fizyczny zespół uczniów dla konkretnego cyklu lekcji pod okiem mentora.")
        
        if not cycles:
            st.warning("Przed przypisaniem grupy musisz zaplanować cykle lekcji w zakładce 'Cykle'.")
        elif not instructors:
            st.warning("Brak zdefiniowanych instruktorów w systemie Kadry. Wprowadź opiekunów w module Kadry.")
        else:
            with st.form("create_group_form"):
                col_g1, col_g2 = st.columns(2)
                with col_g1:
                    nazwa_grupy = st.text_input("Nazwa Grupy*", placeholder="np. Grafika Warsztat Poniedziałek")
                    mentor_id = st.selectbox(
                        "Przypisz Instruktora Prowadzącego*",
                        options=[ins["id"] for ins in instructors],
                        format_func=lambda x: f"{next(ins['imie'] for ins in instructors if ins['id'] == x)} {next(ins['nazwisko'] for ins in instructors if ins['id'] == x)} (ID: {x})"
                    )
                with col_g2:
                    cycle_id_grp = st.selectbox(
                        "Wybierz Cykl Warsztatów*",
                        options=[c["id"] for c in cycles],
                        format_func=lambda x: f"Cykl #{x} (Warsztat ID {next((c['id_warsztat'] for c in cycles if c['id'] == x), '?')})"
                    )
                    
                submitted_grp = st.form_submit_button("💾 Utwórz Grupę Projektową i Zapisz", type="primary")
                if submitted_grp:
                    if not nazwa_grupy.strip():
                        st.error("Proszę podać unikalną nazwę grupy.")
                    else:
                        payload_g = {
                            "nazwa": nazwa_grupy.strip(),
                            "id_cykl_warsztatow": int(cycle_id_grp),
                            "id_opiekun": int(mentor_id)
                        }
                        res_g = APIClient.request("POST", "/workshops/groups", json=payload_g)
                        if res_g.status_code == 201:
                            st.success(f"Pomyślnie utworzono grupę '{nazwa_grupy}'!")
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            try:
                                err = res_g.json().get("detail", "Błąd zapisu")
                            except Exception:
                                err = res_g.text
                            st.error(f"Nie powiodło się przydzielenie grupy: {err}")
