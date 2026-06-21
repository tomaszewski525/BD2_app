import streamlit as st
import pandas as pd
from api_client import APIClient


def _to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _money(value):
    return f"{_to_float(value):.2f} PLN"


# Page Access Guard
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

st.title("🏷️ Katalog Asortymentu i Kategorii")
st.markdown("Środowisko zarządzania kartoteką towarową, wycenami produktów oraz strukturą słowników asortymentowych.")
st.markdown("---")

tab1, tab2 = st.tabs(["📦 Wszystkie Produkty i Usługi", "📂 Struktura Kategorii"])

# --- TAB 1: ALL PRODUCTS ---
with tab1:
    st.subheader("Bieżące artykuły i oferowane usługi warsztatowe")
    
    with st.spinner("Pobieranie asortymentu..."):
        try:
            products = APIClient.get_products()
        except Exception as e:
            products = []
            st.error(f"Nie udało się połączyć z API: {e}")
            
    if not products:
        st.info("Brak zarejestrowanych produktów w katalogu.")
    else:
        df_p = pd.DataFrame(products)
        # Sort and clean columns for Polish professional interface
        df_p_pretty = df_p.rename(columns={
            "id": "ID",
            "nazwa": "Nazwa Produktu/Usługi",
            "kod_sku": "Kod SKU",
            "cena_sprzedazy": "Cena Sprzedaży (PLN)",
            "cena_zakupu": "Cena Zakupu (PLN)",
            "jednostka_miary": "Jednostka Miary",
            "typ": "Typ",
            "opis": "Opis Katalogowy",
            "id_kategoria": "ID Kategorii",
            "id_dostawca": "ID Dostawcy"
        })
        st.dataframe(df_p_pretty, use_container_width=True, hide_index=True)

    # Admin Management Section
    if role == "Administrator":
        st.markdown("---")
        st.subheader("⚡ Zarządzanie Cenami i Wykazem Towarów")
        st.markdown("Masz pełne uprawnienia administratorskie. Możesz dodawać nowe produkty lub korygować ceny sprzedaży.")
        
        col_form1, col_form2 = st.columns([1.6, 1.4], gap="large")
        
        with col_form1:
            st.markdown("#### ➕ Rejestracja Nowego Towaru/Usługi")
            with st.spinner("Wczytywanie kategorii słownikowych..."):
                try:
                    categories = APIClient.get_categories()
                except Exception:
                    categories = []
                    
            with st.form("create_product_form", clear_on_submit=True):
                nazwa = st.text_input("Nazwa artykułu*", placeholder="np. Kredka akwarelowa Derwent Indigo")
                sku = st.text_input("Kod SKU (musi być unikalny)*", placeholder="np. KR-INDIGO-01")
                
                c_p1, c_p2 = st.columns(2)
                with c_p1:
                    cena_sprz = st.number_input("Cena sprzedaży na kasie (PLN)*", min_value=0.01, value=15.00, step=1.0)
                    jm = st.selectbox("Jednostka miary*", ["Sztuka", "Zestaw", "Opakowanie", "Metr", "Arkusz"])
                with c_p2:
                    cena_zak = st.number_input("Cena zakupu u dostawcy (PLN)", min_value=0.0, value=0.0, step=1.0)
                    typ = st.selectbox("Typ asortymentu*", ["towar", "usługa"])
                    
                opis = st.text_area("Opis techniczny", placeholder="Cechy fizyczne, zalecenia, specyfikacja...")
                
                if categories:
                    category_id = st.selectbox(
                        "Kategoria nadrzędna*", 
                        [c["id"] for c in categories], 
                        format_func=lambda x: f"ID {x}: {next(c['nazwa'] for c in categories if c['id'] == x)}"
                    )
                else:
                    category_id = st.number_input("Wpisz ID Kategorii ręcznie*", min_value=1, step=1)
            
                submitted_prod = st.form_submit_button("📥 Zapisz artykuł w bazie Oracle", type="primary")
                if submitted_prod:
                    if not nazwa.strip() or not sku.strip():
                        st.error("Pola Nazwa oraz Kod SKU są absolutnie wymagane!")
                    else:
                        payload = {
                            "nazwa": nazwa.strip(),
                            "kod_sku": sku.strip().upper(),
                            "cena_sprzedazy": float(cena_sprz),
                            "cena_zakupu": float(cena_zak) if cena_zak > 0.0 else None,
                            "jednostka_miary": jm,
                            "typ": typ,
                            "opis": opis.strip() if opis else None,
                            "id_kategoria": int(category_id),
                            "id_dostawca": None
                        }
                        new_prod = APIClient.create_product(payload)
                        if new_prod:
                            st.success(f"🎉 Sukces! Pomyślnie dodano artykuł '{new_prod['nazwa']}' o ID {new_prod['id']}.")
                            st.rerun()
                            
        with col_form2:
            st.markdown("#### ✏️ Szybka Korekcja i Edycja Ceny Sprzedaży")
            st.markdown("Wybierz dowolną pozycję z katalogu, aby zapisać nową cenę detaliczną bezpośrednio w Oracle.")
            
            if not products:
                st.info("Brak aktywnych produktów do edycji wyceny.")
            else:
                prod_opts = {
                    p["id"]: f"{p['nazwa']} ({p['kod_sku']}) — Obecna: {_money(p.get('cena_sprzedazy'))}"
                    for p in products
                }
                
                selected_edit_id = st.selectbox(
                    "Wybierz produkt z katalogu*",
                    options=list(prod_opts.keys()),
                    format_func=lambda x: prod_opts[x]
                )
                
                p_ref = next(p for p in products if p["id"] == selected_edit_id)
                new_price = st.number_input(
                    "Nowa cena sprzedaży brutto (PLN)*",
                    min_value=0.01,
                    value=_to_float(p_ref.get("cena_sprzedazy")),
                    step=0.50,
                    key="price_edit_field"
                )
                
                if st.button("💾 Zmień cenę sprzedaży", use_container_width=True, type="primary"):
                    with st.spinner("Wysyłanie rekordu ceny do Oracle..."):
                        response = APIClient.request(
                            "PUT", 
                            f"/assortment/products/{int(selected_edit_id)}/price", 
                            json={"cena_sprzedazy": float(new_price)}
                        )
                        if response.status_code == 200:
                            st.toast("Wycena została skorygowana!", icon="✅")
                            st.success(f"Pomyślnie zmieniono cenę produktu **{p_ref['nazwa']}** na **{new_price:.2f}** PLN!")
                            st.rerun()
                        else:
                            try:
                                err = response.json().get("detail", "Błąd transakcji")
                            except Exception:
                                err = response.text
                            st.error(f"Oracle wycofał operację edycji: {err}")

# --- TAB 2: CATEGORIES CATALOG ---
with tab2:
    st.subheader("Struktura Słownika Kategorii i Zależności")
    
    with st.spinner("Pobieranie słownika kategorii..."):
        try:
            categories_list = APIClient.get_categories()
        except Exception:
            categories_list = []
            
    if not categories_list:
        st.info("Brak zdefiniowanych kategorii słownikowych.")
    else:
        df_c = pd.DataFrame(categories_list)
        df_c_pretty = df_c.rename(columns={
            "id": "ID Kategorii",
            "nazwa": "Nazwa Kategorii",
            "opis": "Opis / Przeznaczenie",
            "id_kategoria_nadrz": "ID Kategorii Nadrzędnej"
        })
        st.dataframe(df_c_pretty, use_container_width=True, hide_index=True)
        
    if role == "Administrator":
        st.markdown("---")
        st.subheader("➕ Spawnowanie Nowej Kategorii Słownej")
        st.markdown("Rozbuduj gałęzie drzewa katalogowego o dodatkowe działy.")
        
        with st.form("create_cat_form", clear_on_submit=True):
            nazwa_cat = st.text_input("Nazwa Kategorii*", placeholder="np. Sztalugi drewniane")
            opis_cat = st.text_area("Szczegóły / Opis działu", placeholder="Służy do grupowania sprzętu ekspozycyjnego i roboczego...")
            
            if categories_list:
                parent_id = st.selectbox(
                    "Wybierz kategorię nadrzędną (Opcjonalnie)", 
                    [None] + [c["id"] for c in categories_list], 
                    format_func=lambda x: "Brak (Główna kategoria nadrzędna)" if x is None else f"ID {x}: {next(c['nazwa'] for c in categories_list if c['id'] == x)}"
                )
            else:
                parent_id = None
                
            submitted_cat = st.form_submit_button("📂 Utwórz kategorię bazy", type="primary")
            if submitted_cat:
                if not nazwa_cat.strip():
                    st.error("Proszę wpisać nazwę tworzonej kategorii!")
                else:
                    payload_cat = {
                        "nazwa": nazwa_cat.strip(),
                        "opis": opis_cat.strip() if opis_cat else None,
                        "id_kategoria_nadrz": parent_id
                    }
                    res_cat = APIClient.create_category(payload_cat)
                    if res_cat:
                        st.success(f"Pomyślnie dodano nową kategorię słownikową '{res_cat['nazwa']}'!")
                        st.rerun()
