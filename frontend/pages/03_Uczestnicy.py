import streamlit as st
from datetime import date
from api_client import APIClient

# Page Access Guard - Sprzedawca, Koordynator warsztatów and Administrator only
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

if role not in ["Sprzedawca", "Koordynator warsztatów", "Administrator"]:
    st.error("Brak uprawnień. Ta strona dostępna jest dla ról: Sprzedawca, Koordynator warsztatów oraz Administrator.")
    st.stop()

st.title("🙋‍♂️ Obsługa Uczestników i Zapisy")
st.markdown("Rejestruj nowych kursantów w bazie danych Oracle i przypisuj ich do grup warsztatowych z automatycznym sprawdzaniem limitów miejsc.")
st.markdown("---")

tab_enroll, tab_existing = st.tabs(["🆕 Rejestracja i Zapis", "👥 Kartoteka Uczestników & Grupy"])

with tab_enroll:
    st.subheader("📝 Krok 1 & 2: Rejestracja i zapis na grupę zajęciową")
    st.markdown("Wypełnij poniższy formularz, aby utworzyć nową kartę uczestnika i automatycznie wpisać go na wybrane zajęcia.")

    with st.form("unified_registration_form"):
        # Personal details
        c_p1, c_p2 = st.columns(2)
        with c_p1:
            imie = st.text_input("Imię uczestnika*", placeholder="np. Kasia")
            email_raw = st.text_input("Adres E-mail", placeholder="np. kasia@example.com")
            data_urodzenia = st.date_input("Data urodzenia*", value=date(2005, 1, 1), min_value=date(1920, 1, 1))
        with c_p2:
            nazwisko = st.text_input("Nazwisko uczestnika*", placeholder="np. Kowalska")
            telefon = st.text_input("Telefon kontaktowy", placeholder="np. +48 500 600 700")
            
        # Minor / legal guardian section
        is_minor = st.checkbox("Osoba niepełnoletnia (Wiek poniżej 18 roku życia)", help="Jeżeli uczestnik nie ukończył 18 lat, baza danych Oracle (trg_UCZESTNIK_opiekun) wymaga uzupełnienia danych opiekuna prawnego.")
        
        # Guardian info displayed or managed conditionally inside form
        st.markdown("**Dane opiekuna prawnego** (wymagane, jeżeli zaznaczono opcję powyżej)")
        col_g1, col_g2, col_g3 = st.columns(3)
        with col_g1:
            imie_opiekuna = st.text_input("Imię opiekuna", placeholder="np. Anna")
        with col_g2:
            nazwisko_opiekuna = st.text_input("Nazwisko opiekuna", placeholder="np. Kowalska")
        with col_g3:
            telefon_opiekuna = st.text_input("Telefon opiekuna", placeholder="np. +48 700 800 900")
            
        st.markdown("---")
        st.markdown("🤖 **Wybierz cel i opłacenie zapisu**")
        
        # Pull active groups
        with st.spinner("Pobieranie grup..."):
            try:
                groups = APIClient.get_groups()
            except Exception as e:
                groups = []
                st.error(f"Nie udało się połączyć z API grup: {e}")
                
        if not groups:
            st.warning("Brak utworzonych grup zajęciowych w systemie. Koordynator musi najpierw utworzyć cykl i grupę.")
            st.form_submit_button("Zatwierdź", disabled=True)
        else:
            group_map = {g["id"]: g for g in groups}
            group_options = {
                g["id"]: f"{g['nazwa']} (Zapisanych: {g['liczba_zapisanych']})"
                for g in groups
            }
            
            selected_grp_id = st.selectbox(
                "Wybierz grupę zajęciową*",
                options=list(group_options.keys()),
                format_func=lambda x: group_options[x]
            )
            
            metoda_platnosci = st.selectbox("Forma wniesienia opłaty*", ["Karta", "Gotówka", "Przelew"])
            
            submitted_enroll = st.form_submit_button("💾 REJESTRUJ I ZAPISZ NA WARSZTATY", type="primary")
            
            if submitted_enroll:
                # Basic client validations
                if not imie.strip() or not nazwisko.strip():
                    st.error("Imię i Nazwisko uczestnika są polami obowiązkowymi!")
                else:
                    # Clean optional fields
                    email = email_raw.strip() if email_raw.strip() else None
                    tel = telefon.strip() if telefon.strip() else None
                    guardian_name = imie_opiekuna.strip() if imie_opiekuna.strip() else None
                    guardian_surname = nazwisko_opiekuna.strip() if nazwisko_opiekuna.strip() else None
                    guardian_tel = telefon_opiekuna.strip() if telefon_opiekuna.strip() else None
                    
                    # 1. Build participant registration payload
                    participant_payload = {
                        "imie": imie.strip(),
                        "nazwisko": nazwisko.strip(),
                        "email": email,
                        "telefon": tel,
                        "data_urodzenia": data_urodzenia.isoformat(),
                        "imie_opiekuna": guardian_name,
                        "nazwisko_opiekuna": guardian_surname,
                        "telefon_opiekuna": guardian_tel
                    }
                    
                    with st.spinner("Rejestracja nowej karty klienta..."):
                        reg_res = APIClient.request("POST", "/uczestnicy", json=participant_payload)
                        
                        if reg_res.status_code == 201:
                            new_participant = reg_res.json()
                            new_id = new_participant["id"]
                            st.success(f"🎉 Sukces! Zarejestrowano klienta o ID: **{new_id}**")
                            
                            # 2. Automatically chain enrollment to selected group
                            with st.spinner("Zapisywanie na grupę zajęciową..."):
                                enrollment_payload = {
                                    "id_uczestnik": new_id,
                                    "id_grupa_zajeciowa": selected_grp_id,
                                    "metoda_platnosci": metoda_platnosci
                                }
                                
                                enroll_res = APIClient.request("POST", "/uczestnicy/zapis", json=enrollment_payload)
                                if enroll_res.status_code == 201:
                                    enroll_data = enroll_res.json()
                                    st.success(f"🎓 Zapis zatwierdzony! **{imie} {nazwisko}** dopisany/a do grupy **{group_map[selected_grp_id]['nazwa']}**.")
                                    st.info(f"**ID Zapisu:** {enroll_data['id']} | **ID Powiązanej Transakcji Kasowej:** #{enroll_data['id_zamowienia']}")
                                    st.balloons()
                                else:
                                    try:
                                        err_msg = enroll_res.json().get("detail", "Błąd zapisu")
                                    except Exception:
                                        err_msg = enroll_res.text
                                    st.error(f"⚠️ Rejestracja uczestnika powiodła się, lecz ZAPIS NA GRUPĘ został odrzucony przez bazę danych Oracle: {err_msg}")
                                    st.info(f"Koordynator może dopisać klienta ręcznie za pomocą ID: {new_id} w panelu obok.")
                        else:
                            try:
                                err_msg = reg_res.json().get("detail", "Błąd rejestracji")
                            except Exception:
                                err_msg = reg_res.text
                            st.error(f"❌ Rejestracja odrzucona przez system Oracle: {err_msg}")

with tab_existing:
    col_x1, col_x2 = st.columns([1.3, 1.7], gap="large")
    
    with col_x1:
        st.subheader("✍️ Zapisz zarejestrowanego klienta")
        st.markdown("Wyszukaj i dopisz wybranego uczestnika do nowej grupy z wykorzystaniem jego ID.")
        
        # Load participants list
        with st.spinner("Wczytywanie listy klientów..."):
            part_res = APIClient.request("GET", "/uczestnicy")
            if part_res.status_code == 200:
                participants_list = part_res.json()
            else:
                participants_list = []
                
        if not participants_list:
            st.info("Brak zarejestrowanych uczestników. Użyj formularza po lewej stronie, aby dodać pierwszego klienta.")
        else:
            part_options = {
                p["id"]: f"ID {p['id']}: {p['imie']} {p['nazwisko']} ({p['data_urodzenia'] or 'Brak daty'})"
                for p in participants_list
            }
            
            selected_part_id = st.selectbox(
                "Wybierz zarejestrowanego uczestnika",
                options=list(part_options.keys()),
                format_func=lambda x: part_options[x]
            )
            
            # Fetch groups again to ensure values are current
            groups_active = []
            try:
                groups_active = APIClient.get_groups()
            except Exception:
                pass
                
            if not groups_active:
                st.warning("Brak aktywnych grup zajęciowych.")
            else:
                group_opts_active = {
                    g["id"]: f"{g['nazwa']} (Zapisanych: {g['liczba_zapisanych']})"
                    for g in groups_active
                }
                
                selected_group_id_ex = st.selectbox(
                    "Wybierz docelową grupę*",
                    options=list(group_opts_active.keys()),
                    format_func=lambda x: group_opts_active[x],
                    key="existing_grp_picker"
                )
                
                metoda_platnosci_ex = st.selectbox("Forma płatności (istniejący)*", ["Karta", "Gotówka", "Przelew"], key="exist_pay_method")
                
                if st.button("🚀 Dopiś do grupy", use_container_width=True, type="primary"):
                    enroll_payload = {
                        "id_uczestnik": selected_part_id,
                        "id_grupa_zajeciowa": selected_group_id_ex,
                        "metoda_platnosci": metoda_platnosci_ex
                    }
                    
                    with st.spinner("Zamykanie transakcji zapisu..."):
                        enroll_res = APIClient.request("POST", "/uczestnicy/zapis", json=enroll_payload)
                        if enroll_res.status_code == 201:
                            enroll_data = enroll_res.json()
                            st.success(f"🎓 Dodano uczestnika do zajęć!")
                            st.info(f"**ID Zapisu:** {enroll_data['id']} | **ID Zamówienia:** #{enroll_data['id_zamowienia']}")
                            st.rerun()
                        else:
                            try:
                                err_msg = enroll_res.json().get("detail", "Błąd zapisu")
                            except Exception:
                                err_msg = enroll_res.text
                            st.error(f"❌ Odmowa zapisu: {err_msg}")
                            
    with col_x2:
        st.subheader("📋 Lista zarejestrowanych osób w systemie")
        if not participants_list:
            st.info("Pusta baza uczestników.")
        else:
            display_data = []
            for p in participants_list:
                display_data.append({
                    "ID": p["id"],
                    "Imię i Nazwisko": f"{p['imie']} {p['nazwisko']}",
                    "Email": p["email"] or "Brak",
                    "Telefon": p["telefon"] or "Brak",
                    "Urodziny": p["data_urodzenia"] or "Brak",
                    "Opiekun": f"{p['imie_opiekuna'] or ''} {p['nazwisko_opiekuna'] or ''}".strip() or "N/A"
                })
            st.dataframe(display_data, use_container_width=True, hide_index=True)
            
        st.subheader("🔍 Sprawdź skład grupy zajęciowej")
        groups_list_sec = []
        try:
            groups_list_sec = APIClient.get_groups()
        except Exception:
            pass
            
        if groups_list_sec:
            grp_select_review_id = st.selectbox(
                "Wybierz grupę do wylistowania składu osobowego",
                options=[g["id"] for g in groups_list_sec],
                format_func=lambda x: next((g["nazwa"] for g in groups_list_sec if g["id"] == x), str(x))
            )
            
            with st.spinner("Pobieranie listy uczniów..."):
                rev_res = APIClient.request("GET", f"/uczestnicy/grupy/{grp_select_review_id}")
                if rev_res.status_code == 200:
                    students = rev_res.json()
                    if not students:
                        st.info("Ta grupa nie posiada jeszcze zapisanych uczestników.")
                    else:
                        st.write(f"Zapisani uczestnicy ({len(students)} osób):")
                        stud_df = []
                        for idx, s in enumerate(students):
                            stud_df.append({
                                "Lp": idx + 1,
                                "ID Uczestnika": s["id_uczestnik"],
                                "Imię": s["imie_uczestnika"],
                                "Nazwisko": s["nazwisko_uczestnika"],
                                "Data Zapisu": s["data_zapisu"],
                                "Status": s["status_zapisu"]
                            })
                        st.dataframe(stud_df, use_container_width=True, hide_index=True)
                else:
                    st.error("Nie udało się pobrać uczestników wybranej grupy.")
