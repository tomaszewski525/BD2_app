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

st.title("👥 Zarządzanie Kadrami i Mentorami")
st.markdown("Środowisko administracyjne i kadrowe służące do zarządzania zatrudnieniem pracowników sklepu oraz kwalifikacjami opiekunów artystycznych.")
st.markdown("---")

# Navigation tabs based on user role permissions
# "Kadry i opiekunowie: Sprzedawca (-), Magazynier (-), Koordynator (instruktorzy - podgląd + edycja), Administrator (pełne)"
ALLOWED_ROLES = ["Koordynator warsztatów", "Administrator"]
if role not in ALLOWED_ROLES:
    st.error("Brak uprawnień. Ta strona dostępna jest wyłącznie dla roli Koordynator warsztatów oraz Administrator.")
    st.stop()

# Build tabs dynamically to ensure clean layout
if role == "Administrator":
    tab_titles = ["💼 Pracownicy Sklepu (Zatrudnienie)", "🎨 Opiekunowie / Instruktorzy (Warsztaty)"]
    tabs = st.tabs(tab_titles)
    tab_emp = tabs[0]
    tab_inst = tabs[1]
else:
    tab_titles = ["🎨 Opiekunowie / Instruktorzy (Warsztaty)"]
    tabs = st.tabs(tab_titles)
    tab_emp = None
    tab_inst = tabs[0]

# --- TAB 1: PRACOWNICY (Administrator only) ---
if tab_emp is not None:
    with tab_emp:
        st.subheader("Baza i Kartoteki Pracowników")
        st.markdown("Pełna ewidencja zatrudnienia pracowników stacjonarnych sklepu plastycznego.")
        
        with st.spinner("Pobieranie danych pracowników..."):
            try:
                employees = APIClient.get_employees()
            except Exception as e:
                employees = []
                st.error(f"Nie udało się połączyć ze słownikiem pracowników: {e}")
                
        if not employees:
            st.info("Brak zadeklarowanych pracowników w systemie.")
        else:
            df_emp = pd.DataFrame(employees)
            df_emp_pretty = df_emp.rename(columns={
                "id": "ID Pracownika",
                "imie": "Imię",
                "nazwisko": "Nazwisko",
                "stanowisko": "Stanowisko / Rola",
                "data_zatrudnienia": "Data Zatrudnienia",
                "telefon": "Telefon kontaktowy",
                "email": "E-mail służbowy",
                "id_przelozony": "ID Przełożonego"
            })
            st.dataframe(df_emp_pretty, use_container_width=True, hide_index=True)
            
        st.markdown("---")
        st.subheader("➕ Rejestracja Nowego Pracownika")
        st.markdown("Dodaj kartotekę pracowniczą bezpośrednio do bazy danych Oracle. Nowy pracownik będzie mógł się zalogować przy użyciu podanego adresu e-mail.")
        
        employee_map = {e["id"]: f"{e['imie']} {e['nazwisko']}" for e in employees}
        
        with st.form("register_employee_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                imie = st.text_input("Imię*", placeholder="np. Michał")
                nazwisko = st.text_input("Nazwisko*", placeholder="np. Zieliński")
                stanowisko = st.selectbox(
                    "Stanowisko / Rola systemowa*", 
                    ["Sprzedawca", "Magazynier", "Koordynator warsztatów", "Administrator"]
                )
            with col2:
                data_zat = st.date_input("Data zatrudnienia*", value=date.today())
                tel = st.text_input("Telefon", placeholder="np. +48 600 700 800")
                email = st.text_input("Służbowy adres E-mail*", placeholder="np. m.zielinski@artstore.com")
                
            st.markdown("**Relacje podległości służbowej**")
            if employees:
                manager_id = st.selectbox(
                    "Bezpośredni Przełożony (Opcjonalnie)",
                    [None] + [e["id"] for e in employees],
                    format_func=lambda x: "Brak przełożonego (Kierownik / Zarząd)" if x is None else f"ID {x}: {employee_map[x]}"
                )
            else:
                manager_id = None
                
            submitted_emp = st.form_submit_button("💼 Zarejestruj nową kartę pracownika", type="primary")
            if submitted_emp:
                if not imie.strip() or not nazwisko.strip() or not email.strip():
                    st.error("Imię, nazwisko oraz e-mail służbowy są obowiązkowe!")
                else:
                    payload = {
                        "imie": imie.strip(),
                        "nazwisko": nazwisko.strip(),
                        "stanowisko": stanowisko,
                        "data_zatrudnienia": data_zat.isoformat(),
                        "telefon": tel.strip() if tel else None,
                        "email": email.strip().lower(),
                        "id_przelozony": manager_id
                    }
                    response = APIClient.request("POST", "/hr/employees", json=payload)
                    if response.status_code == 201:
                        st.success(f"🎉 Pomyślnie utworzono systemową kartotekę nowego pracownika: '{imie} {nazwisko}'!")
                        st.rerun()
                    else:
                        try:
                            err_msg = response.json().get("detail", "Błąd zapisu")
                        except Exception:
                            err_msg = response.text
                        st.error(f"Rejestracja odrzucona przez Oracle: {err_msg}")


# --- TAB 2: INSTRUCTORS / CAREGIVERS (Admin and Coordinator) ---
if tab_inst is not None:
    with tab_inst:
        st.subheader("Ewidencja Instruktorów i Opiekunów Warsztatów")
        st.markdown("Przeglądaj, certyfikuj i edytuj kwalifikacje dydaktyczne mistrzów prowadzących grupy warsztatowe.")
    
    with st.spinner("Pobieranie listy instruktorów..."):
        try:
            instructors = APIClient.get_instructors()
        except Exception as e:
            instructors = []
            st.error(f"Nie udało się połączyć z API instruktorów: {e}")
            
    if not instructors:
        st.info("Brak zadeklarowanych opiekunów warsztatów w systemie.")
    else:
        df_inst = pd.DataFrame(instructors)
        df_inst_pretty = df_inst.rename(columns={
            "id": "ID Opiekuna",
            "imie": "Imię",
            "nazwisko": "Nazwisko",
            "email": "E-mail kontaktowy",
            "telefon": "Telefon kontaktowy",
            "kwalifikacje": "Wymogi i Kwalifikacje Dydaktyczne",
            "id_pracownik": "ID Pracownika Sklepu"
        })
        st.dataframe(df_inst_pretty, use_container_width=True, hide_index=True)
        
    st.markdown("---")
    st.subheader("⚡ Administracja i Zmiany Prowadzących")
    
    col_ins1, col_ins2 = st.columns([1.5, 1.5], gap="large")
    
    with col_ins1:
        st.markdown("#### ➕ Rejestracja Nowego Opiekuna")
        st.markdown("Zrejestruj nową postać nauczyciela/artysty z własnym zakresem specjalizacji.")
        with st.form("create_instructor_form", clear_on_submit=True):
            ins_imie = st.text_input("Imię*", placeholder="np. Anna")
            ins_nazwisko = st.text_input("Nazwisko*", placeholder="np. Kowalczyk")
            ins_email = st.text_input("E-mail powiadomień*", placeholder="np. a.kowalczyk@gmail.com")
            ins_tel = st.text_input("Telefon", placeholder="np. +48 700 300 400")
            ins_kwal = st.text_area("Uprawnienia / Certyfikaty dydaktyczne", placeholder="np. Absolwent ASP, certyfikat nauczyciela rysunku węglem...")
            
            st.markdown("**Powiązanie z kontem pracownika**")
            # If we are Administrator, we can list employees to bind
            employees_ref = []
            try:
                # Use request directly if user is not Administrator to bypass local endpoint restriction
                employees_ref = APIClient.get_employees() if role == "Administrator" else []
            except Exception:
                pass
                
            if employees_ref:
                ins_prac_id = st.selectbox(
                    "Powiąż z pracownikiem stacjonarnym (Opcjonalnie)",
                    [None] + [e["id"] for e in employees_ref],
                    format_func=lambda x: "Brak powiązania (Nauczyciel kontraktowy)" if x is None else f"ID {x}: {e_map[x]}" if (e_map := {emp['id']: f"{emp['imie']} {emp['nazwisko']}" for emp in employees_ref}) else str(x)
                )
            else:
                ins_prac_id = None
                
            submitted_ins = st.form_submit_button("🎨 Utwórz kartę opiekuna artystycznego", type="primary")
            if submitted_ins:
                if not ins_imie.strip() or not ins_nazwisko.strip() or not ins_email.strip():
                    st.error("Imię, nazwisko oraz e-mail kontaktowy są polami wymaganymi!")
                else:
                    payload_ins = {
                        "imie": ins_imie.strip(),
                        "nazwisko": ins_nazwisko.strip(),
                        "email": ins_email.strip().lower(),
                        "telefon": ins_tel.strip() if ins_tel else None,
                        "kwalifikacje": ins_kwal.strip() if ins_kwal else None,
                        "id_pracownik": ins_prac_id
                    }
                    response_ins = APIClient.request("POST", "/hr/instructors", json=payload_ins)
                    if response_ins.status_code == 201:
                        st.success(f"🎨 Pomyślnie zewidencjonowano nowego opiekuna: '{ins_imie} {ins_nazwisko}'!")
                        st.rerun()
                    else:
                        try:
                            err = response_ins.json().get("detail", "Błąd zapisu")
                        except Exception:
                            err = response_ins.text
                        st.error(f"Nie powiodła się ewidencja opiekuna: {err}")
                        
    with col_ins2:
        st.markdown("#### ✏️ Edycja Profilu i Kompetencji")
        st.markdown("Modyfikuj certyfikaty, sposoby kontaktu oraz kwalifikacje nauczycieli chronione regułami Oracle.")
        
        if not instructors:
            st.info("Brak aktywnych instruktorów do edycji profilu.")
        else:
            instructor_map = {ins["id"]: ins for ins in instructors}
            inst_select_id = st.selectbox(
                "Wybierz Opiekuna do modyfikacji*",
                options=list(instructor_map.keys()),
                format_func=lambda x: f"Opiekun ID #{x}: {instructor_map[x]['imie']} {instructor_map[x]['nazwisko']}"
            )
            
            curr_inst = instructor_map[inst_select_id]
            
            with st.form(f"edit_instructor_form_{inst_select_id}"):
                up_imie = st.text_input("Imię*", value=curr_inst["imie"])
                up_nazwisko = st.text_input("Nazwisko*", value=curr_inst["nazwisko"])
                up_email = st.text_input("E-mail powiadomień*", value=curr_inst["email"] or "")
                up_tel = st.text_input("Telefon", value=curr_inst["telefon"] or "")
                up_kwal = st.text_area("Uprawnienia / Certyfikaty dydaktyczne", value=curr_inst["kwalifikacje"] or "")
                
                submitted_up = st.form_submit_button("💾 Zapisz zmiany w profilu instruktora", type="primary")
                if submitted_up:
                    if not up_imie.strip() or not up_nazwisko.strip() or not up_email.strip():
                        st.error("Imię, nazwisko oraz e-mail są wymagane!")
                    else:
                        payload_up = {
                            "imie": up_imie.strip(),
                            "nazwisko": up_nazwisko.strip(),
                            "email": up_email.strip().lower(),
                            "telefon": up_tel.strip() if up_tel else None,
                            "kwalifikacje": up_kwal.strip() if up_kwal else None
                        }
                        updated_ins = APIClient.update_instructor(int(inst_select_id), payload_up)
                        if updated_ins:
                            st.success(f"Pomyślnie zaktualizowano kartotekę nauczyciela '{updated_ins['imie']} {updated_ins['nazwisko']}'!")
                            st.rerun()
                        else:
                            st.error("Wystąpił błąd podczas zapisywania zmian profilowych.")
