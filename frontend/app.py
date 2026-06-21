import streamlit as st
from api_client import APIClient

# Page-wide Configuration
st.set_page_config(
    page_title="ArtStore ERP",
    page_icon="🎨",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Elegant CSS Styling
st.markdown("""
<style>
    /* Premium visual identity styles */
    .main {
        background-color: #fafafa;
    }
    div[data-testid="stSidebar"] {
        background-color: #f1f3f5;
    }
    .stButton>button {
        border-radius: 6px;
    }
    .stTextInput>div>div>input {
        border-radius: 6px;
    }
    .report-card {
        padding: 1.5rem;
        border-radius: 8px;
        background-color: white;
        border: 1px solid #e9ecef;
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session State values
if "access_token" not in st.session_state:
    st.session_state["access_token"] = None
if "user" not in st.session_state:
    st.session_state["user"] = None

# Logged-out Flow (Login Form screen)
if not st.session_state["access_token"] or not st.session_state["user"]:
    st.markdown("<p style='text-align: center; font-size: 3rem;'>🎨</p>", unsafe_allow_html=True)
    st.markdown("<h1 style='text-align: center; font-family: sans-serif; margin-bottom: 0.5rem;'>Panel Pracowniczy ArtStore</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; color: #6c757d; margin-bottom: 2rem;'>Zintegrowany system ERP dla obsługi sprzedaży, warsztatów, dostaw i magazynu</p>", unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 1.5, 1])
    with col2:
        with st.container(border=True):
            st.subheader("🔑 Logowanie")
            
            with st.form("login_form", clear_on_submit=False):
                email = st.text_input("Służbowy adres e-mail", placeholder="np. dyrektor@artstore.com lub magazynier@artstore.com")
                password = st.text_input("Hasło systemowe", type="password", value="demo123", placeholder="Wpisz hasło pracownika")
                submitted = st.form_submit_button("Zaloguj się", use_container_width=True)
                
                if submitted:
                    if not email.strip():
                        st.error("Wpisz adres e-mail pracownika.")
                    else:
                        with st.spinner("Uwierzytelnianie..."):
                            login_res = APIClient.login(email.strip(), password)
                            if login_res:
                                user_info = APIClient.get_me()
                                if user_info:
                                    st.session_state["user"] = user_info
                                    st.toast(f"Witaj, {user_info['imie']} {user_info['nazwisko']}!", icon="👋")
                                    st.rerun()
                                else:
                                    st.error("Błąd: Nie udało się pobrać danych profilowych pracownika.")
            
            st.info("💡 **Wskazówka:** System uwierzytelnia pocztę pracownika z tabeli `PRACOWNIK`. Przykładowe konta do testów w bazie: `admin@artstore.com`, `magazynier@artstore.com`, `sprzedawca@artstore.com` lub `koordynator@artstore.com`.")

# Logged-in Flow (Dynamic Role-Based Navigation)
else:
    user = st.session_state["user"]
    role = user["role"]
    
    # Define pages following the exact naming and structural patterns
    home_page = st.Page("pages/01_Strona_Glowna.py", title="Strona Główna", icon="🏠", default=True)
    sales_page = st.Page("pages/02_Sprzedaz.py", title="Sprzedaż i Klienci", icon="🛒")
    participants_page = st.Page("pages/03_Uczestnicy.py", title="Obsługa Uczestników", icon="🙋‍♂️")
    deliveries_page = st.Page("pages/04_Dostawy.py", title="Dostawy towarów", icon="📦")
    warehouse_page = st.Page("pages/04_Magazyn.py", title="Stan Magazynowy", icon="🏢")
    workshops_page = st.Page("pages/05_Warsztaty.py", title="Zarządzanie Warsztatami", icon="🎭")
    assortment_page = st.Page("pages/06_Asortyment.py", title="Katalog Asortymentu", icon="🏷️")
    hr_page = st.Page("pages/07_Kadry.py", title="Karty Pracowników & Opiekunów", icon="👥")
    dashboard_page = st.Page("pages/08_Dashboard_Zarzadczy.py", title="Dashboard Zarządczy", icon="📈")
    reports_oper_page = st.Page("pages/09_Raporty_Operacyjne.py", title="Raporty Operacyjne", icon="📊")

    # Define Role-Based Access Control list of links matching Section 4 guidelines
    accessible_pages = [home_page]

    if role == "Administrator":
        # Full unrestricted access to all modules and system files
        accessible_pages.extend([
            sales_page,
            participants_page,
            deliveries_page,
            warehouse_page,
            workshops_page,
            assortment_page,
            hr_page,
            dashboard_page,
            reports_oper_page
        ])
    elif role == "Sprzedawca":
        # Sales management focused workspace
        accessible_pages.extend([
            sales_page,
            participants_page,
            warehouse_page,       # Read-only access enforced inside the file
            assortment_page,      # Read-only access enforced inside the file
            reports_oper_page     # Filtered to supervisor sales records
        ])
    elif role == "Magazynier":
        # Logistics workspace matching Section 4.3 & deliveries
        accessible_pages.extend([
            deliveries_page,
            warehouse_page,       # Full edit/adjustments access
            assortment_page,      # Read-only catalog details
            reports_oper_page     # Stores inventory valuations / stock turnover
        ])
    elif role == "Koordynator warsztatów":
        # Education and masterclasses coordinator workspace
        accessible_pages.extend([
            workshops_page,       # Full edit of courses, cycles, editions
            participants_page,
            hr_page,              # Limited edit: Instructors list and records adjustment
            warehouse_page,       # Read-only stock levels review for masterclasses planning
            reports_oper_page     # Class bookings and capacity charts
        ])
    
    # Group the pages nicely into Sidebar Navigation Sections
    navigation_layout = {
        "Menu": [home_page],
        "Zarządzanie operacyjne": [p for p in accessible_pages if p not in [home_page, dashboard_page, reports_oper_page]],
        "Finanse i Analizy": [p for p in accessible_pages if p in [dashboard_page, reports_oper_page]]
    }
    
    # Ensure empty sections aren't shown, or compile simple list if no modules
    active_sections = {title: plist for title, plist in navigation_layout.items() if len(plist) > 0}
    
    # Execute Streamlit Navigation routing
    pg = st.navigation(active_sections)
    pg.run()
