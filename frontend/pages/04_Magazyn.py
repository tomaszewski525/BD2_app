import streamlit as st
import pandas as pd
from api_client import APIClient

# Page Access Guard
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

st.title("🏢 Stan Magazynowy i Inwentaryzacja")
st.markdown("---")

# Retrieve current stock levels
st.subheader("📊 Bieżące Stany Magazynowe")
with st.spinner("Pobieranie stanów magazynowych z bazy danych Oracle..."):
    stock_data = APIClient.get_stock()

if not stock_data:
    st.info("Brak produktów zarejestrowanych w magazynie lub brak uprawnień.")
else:
    # Convert payload list of dicts to a pandas DataFrame for professional presentation
    df = pd.DataFrame(stock_data)
    
    # Format or select columns to present cleanly
    df_present = df[[
        "id_produkt", "nazwa_produktu", "kod_sku", 
        "ilosc", "ilosc_rezerw", "dostepna_ilosc", 
        "min_ilosc", "max_ilosc", "data_aktualizacji"
    ]]
    
    df_present.columns = [
        "ID Produktu", "Nazwa Produktu", "Kod SKU", 
        "Stan Fizyczny", "Ilość Zarezerwowana", "Dostępna Ilość (Użytkowa)", 
        "Min. Limit", "Max. Limit", "Ostatnia Aktualizacja"
    ]
    
    # Styled table display with pandas styler
    st.dataframe(df_present, use_container_width=True, hide_index=True)

st.markdown("---")

# Correction section guarded by write roles
st.subheader("⚙️ Korekta Stanu / Inwentaryzacja fizyczna")

# Check permissions for edit/correct actions
write_roles = ["Magazynier", "Administrator"]
if role not in write_roles:
    st.warning(f"⚠️ Twoja rola (`{role}`) posiada uprawnienia **wyłącznie do odczytu** stanu magazynu. Korekta stanów wymaga roli Magazyniera lub Administratora.")
else:
    st.markdown("Użyj poniższego formularza, aby zaktualizować **fizyczny stan** produktu na magazynie.")
    
    # Form to submit corrections
    with st.form("inventory_correction_form"):
        col1, col2 = st.columns(2)
        with col1:
            if stock_data:
                # Let user pick product from drop down
                prod_options = {item["id_produkt"]: f"{item['nazwa_produktu']} (S: {item['id_produkt']})" for item in stock_data}
                id_prod_selected = st.selectbox("Wybierz Produkt do korekty", list(prod_options.keys()), format_func=lambda x: prod_options[x])
            else:
                id_prod_selected = st.number_input("ID Produktu", min_value=1, step=1)
                
            ilosc_nowa = st.number_input("Nowy stan fizyczny (na stanie)", min_value=0.0, step=1.0, value=10.0)
            
        with col2:
            min_ilosc = st.number_input("Minimalna ilość alarmowa", min_value=0.0, step=1.0, value=None, placeholder="Opcjonalny próg dolny (alarm)")
            max_ilosc = st.number_input("Maksymalna ilość pojemności", min_value=0.0, step=1.0, value=None, placeholder="Opcjonalna granica górna")
            
        submitted = st.form_submit_button("💾 Wykonaj Korektę Stanów w Bazie")
        
        if submitted:
            correction_payload = {
                "id_produkt": int(id_prod_selected),
                "ilosc_nowa": float(ilosc_nowa),
                "min_ilosc": float(min_ilosc) if min_ilosc is not None else None,
                "max_ilosc": float(max_ilosc) if max_ilosc is not None else None,
            }
            
            with st.spinner("Zamykanie transakcji w Oracle..."):
                updated_res = APIClient.correct_stock(correction_payload)
                if updated_res:
                    st.success("Sukces! Pomyślnie zmodyfikowano stany inwentaryzacyjne w bazie.")
                    st.write(f"**Produkt:** {updated_res['nazwa_produktu']} (ID: {updated_res['id_produkt']})")
                    st.write(f"**Nowy stan fizyczny:** {updated_res['ilosc']} | **Dostępny do wolnej obróbki:** {updated_res['dostepna_ilosc']}")
                    st.rerun()
