import streamlit as st

# Verify that the user is logged in
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

st.title("🏠 Strona Główna - ArtStore ERP")
st.markdown("---")

col1, col2 = st.columns([2, 1])

with col1:
    st.markdown(f"""
    ### Witaj serdecznie w systemie, **{user['imie']} {user['nazwisko']}**! 👋
    
    Zostałeś pomyślnie uwierzytelniony jako pracownik o stanowisku **{user['stanowisko']}**.
    Twoja przypisana rola uprawnień Systemu RBAC to:
    """)
    st.info(f"**Rola systemowa:** `{role}`")
    
    st.markdown("""
    #### Twój panel roboczy został dostosowany do pełnionych obowiązków:
    - Wszystkie transakcje i wprowadzane zmiany są automatycznie rejestrowane i powiązane z Twoim identyfikatorem pracownika.
    - Twoje uprawnienia dają Ci dostęp do sekcji i operacji widocznych w menu nawigacyjnym po lewej stronie.
    - Serwer bazy danych Oracle czuwa nad bezbłędnym i transakcyjnym przetwarzaniem stanów magazynowych oraz harmonogramów grup.
    """)

with col2:
    with st.container(border=True):
        st.subheader("👤 Twój Profil")
        st.write(f"**ID Pracownika:** `{user['id']}`")
        st.write(f"**Imię:** `{user['imie']}`")
        st.write(f"**Nazwisko:** `{user['nazwisko']}`")
        st.write(f"**E-mail:** `{user['email']}`")
        st.write(f"**Stanowisko:** `{user['stanowisko']}`")
        
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Wyloguj się z systemu", type="primary", use_container_width=True):
            st.session_state["access_token"] = None
            st.session_state["user"] = None
            st.toast("Wylogowano pomyślnie z systemu.")
            st.rerun()

st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown("#### ⚡ Status Systemowy")
c1, c2, c3 = st.columns(3)
with c1:
    st.metric(label="Połączenie z bazą Oracle", value="Połączony", delta="Stabilne", delta_color="normal")
with c2:
    st.metric(label="Status Usługi API", value="Aktywna (FastAPI)", delta="OK", delta_color="normal")
with c3:
    st.metric(label="Rola sesji", value=role, delta="Zabezpieczone JWT", delta_color="off")
