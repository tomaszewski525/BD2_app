import streamlit as st
from api_client import APIClient

# Page Access Guard - Sprzedawca and Administrator only
if "user" not in st.session_state or st.session_state["user"] is None:
    st.warning("Ta strona wymaga zalogowania. Przekierowuję...")
    st.stop()

user = st.session_state["user"]
role = user["role"]

if role not in ["Sprzedawca", "Administrator"]:
    st.error("Brak uprawnień. Ta strona dostępna jest wyłącznie dla roli Sprzedawca oraz Administrator.")
    st.stop()

st.title("🛒 Sprzedaż i Obsługa Klienta")
st.markdown("Zintegrowany panel kasowy do obsługi wielopozycyjnych transakcji sprzedaży hurtowej i detalicznej.")
st.markdown("---")

# Initialize cart in session state
if "sales_cart" not in st.session_state:
    st.session_state["sales_cart"] = []


def _to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _money(value):
    return f"{_to_float(value):.2f} PLN"


# Fetch active products from backend
with st.spinner("Pobieranie asortymentu..."):
    try:
        products = APIClient.get_products()
    except Exception as e:
        products = []
        st.error(f"Nie udało się pobrać produktów: {e}")

# Map products by ID for rapid lookup
prod_map = {p["id"]: p for p in products}
products_select_format = {
    p["id"]: f"{p['nazwa']} ({p['kod_sku']}) — {_money(p.get('cena_sprzedazy'))} / {p['jednostka_miary']}"
    for p in products
}

# Split screen into two balanced columns: Add Item (Left) & Current Bill (Right)
col_left, col_right = st.columns([1.2, 1.8], gap="large")

with col_left:
    st.subheader("➕ Dodaj produkt do koszyka")
    
    if not products:
        st.warning("Brak produktów w bazie danych. Wprowadź towary w module Asortyment lub skontaktuj się z administratorem.")
    else:
        selected_prod_id = st.selectbox(
            "Wybierz produkt z katalogu",
            options=list(products_select_format.keys()),
            format_func=lambda x: products_select_format[x],
            key="product_selector"
        )
        
        prod_ref = prod_map[selected_prod_id]
        base_price = _to_float(prod_ref.get("cena_sprzedazy"))
        
        c1, c2 = st.columns(2)
        with c1:
            qty = st.number_input("Ilość (szt / opak.)", min_value=1, value=1, step=1, key="add_qty")
        with c2:
            discount = st.number_input("Rabat (%)", min_value=0.0, max_value=100.0, value=0.0, step=1.0, key="add_discount")
            
        calculated_item_total = base_price * qty * (1 - (discount / 100.0))
        st.info(f"Podgląd pozycji: **{calculated_item_total:.2f}** PLN (Cena bazowa: {base_price:.2f} PLN)")
        
        if st.button("📥 Dodaj do zamówienia", use_container_width=True):
            # Check if product is already in the cart, if yes we can update it or append
            existing_idx = -1
            for idx, item in enumerate(st.session_state["sales_cart"]):
                if item["id_produkt"] == selected_prod_id:
                    existing_idx = idx
                    break
                    
            if existing_idx != -1:
                # Update existing item
                st.session_state["sales_cart"][existing_idx]["ilosc"] += qty
                # Re-calculate discounted value
                st.toast(f"Zaktualizowano ilość dla: **{prod_ref['nazwa']}** (+{qty})", icon="✅")
            else:
                # Append new item
                st.session_state["sales_cart"].append({
                    "id_produkt": selected_prod_id,
                    "nazwa": prod_ref["nazwa"],
                    "cena_jedn": base_price,
                    "ilosc": qty,
                    "rabat": discount,
                    "wartosc": calculated_item_total
                })
                st.toast(f"Dodano do koszyka: **{prod_ref['nazwa']}**", icon="📥")
            st.rerun()

with col_right:
    st.subheader("📋 Zawartość Twojego Koszyka")
    
    if not st.session_state["sales_cart"]:
        st.info("Koszyk jest pusty. Wybierz artykuły z lewego panelu, aby skompletować fakturę/zamówienie.")
    else:
        # Render a nice mock table of items
        cart_data = []
        total_sum = 0.0
        
        for idx, item in enumerate(st.session_state["sales_cart"]):
            # Recalculate to ensure accuracy
            item_total = item["cena_jedn"] * item["ilosc"] * (1 - (item["rabat"] / 100.0))
            st.session_state["sales_cart"][idx]["wartosc"] = item_total
            total_sum += item_total
            
            cart_data.append({
                "Lp": idx + 1,
                "Nazwa Produktu": item["nazwa"],
                "Cena jedn.": f"{item['cena_jedn']:.2f} PLN",
                "Ilość": item["ilosc"],
                "Rabat": f"{item['rabat']:.1f}%",
                "Wartość": f"{item_total:.2f} PLN"
            })
            
        st.dataframe(cart_data, use_container_width=True, hide_index=True)
        
        st.markdown(f"<h3 style='text-align: right; margin-top: 0;'>Suma: <span style='color: #10b981;'>{total_sum:.2f} PLN</span></h3>", unsafe_allow_html=True)
        
        # Action buttons for cart manipulation
        c_act1, c_act2 = st.columns(2)
        with c_act1:
            item_to_remove = st.selectbox(
                "Usuń pozycję (Lp)", 
                options=[i for i in range(1, len(st.session_state["sales_cart"]) + 1)],
                format_func=lambda x: f"Lp {x}: {st.session_state['sales_cart'][x-1]['nazwa']}"
            )
            if st.button("🗑️ Usuń pozycję", use_container_width=True, type="secondary"):
                deleted_item = st.session_state["sales_cart"].pop(item_to_remove - 1)
                st.toast(f"Usunięto z koszyka: **{deleted_item['nazwa']}**", icon="🗑️")
                st.rerun()
                
        with c_act2:
            st.write("") # vertical spacing
            st.write("")
            if st.button("🧹 Wyczyść cały koszyk", use_container_width=True, type="secondary"):
                st.session_state["sales_cart"] = []
                st.toast("Wyczyszczono koszyk", icon="🧹")
                st.rerun()

st.markdown("---")
st.subheader("💵 Szczegóły płatności i Klienta")

col_form1, col_form2 = st.columns(2)
with col_form1:
    id_klient = st.number_input(
        "ID Klienta (Opcjonalne)", 
        min_value=1, 
        step=1, 
        value=None, 
        help="Zostaw puste dla sprzedaży bezimiennej. Baza danych sprawdzi warunki reguł biznesowych."
    )
with col_form2:
    metoda_platnosci = st.selectbox(
        "Metoda płatności", 
        ["Karta", "Gotówka", "Przelew"],
        help="Określa sposób uregulowania płatności na kasie."
    )

# Place Order Action Button
if st.button("💰 ZATWIERDŹ I WYSTAW ZAMÓWIENIE", type="primary", use_container_width=True):
    if not st.session_state["sales_cart"]:
        st.error("Nie można wystawić pustego zamówienia. Dodaj najpierw produkty do koszyka.")
    else:
        # Construct payload matching SalesOrderCreate Pydantic schema
        mapped_pozycje = [
            {
                "id_produkt": int(item["id_produkt"]),
                "ilosc": int(item["ilosc"]),
                "cena_jedn": float(item["cena_jedn"]),
                "rabat": float(item["rabat"])
            } 
            for item in st.session_state["sales_cart"]
        ]
        
        order_payload = {
            "id_klient": id_klient if id_klient else None,
            "metoda_platnosci": metoda_platnosci,
            "pozycje": mapped_pozycje
        }
        
        with st.spinner("Przetwarzanie transakcji w bazie danych Oracle..."):
            response = APIClient.request("POST", "/sales/order", json=order_payload)
            if response.status_code == 201:
                result = response.json()
                st.success(f"🏆 Sukces! Wystawiono zamówienie o ID: **{result['id_zamowienia']}**")
                
                # Render summary of completed transaction
                col_res1, col_res2, col_res3 = st.columns(3)
                with col_res1:
                    st.metric("ID Dokumentu", f"#{result['id_zamowienia']}")
                with col_res2:
                    st.metric("Ostateczna Kwota", _money(result.get("kwota_laczna")))
                with col_res3:
                    st.metric("Status Transakcji", result["status"].upper())
                
                # Clear cart
                st.session_state["sales_cart"] = []
                st.balloons()
            else:
                try:
                    err_msg = response.json().get("detail", "Błąd transakcji dachu Oracle")
                except Exception:
                    err_msg = response.text
                st.error(f"❌ Rejestracja sprzedaży odrzucona przez system: {err_msg}")

st.markdown("---")
st.subheader("🚨 Szybkie anulowanie transakcji")
st.markdown("Służy do awaryjnego wycofywania błędnych zamówień i automatycznego zwrotu zarezerwowanych stanów magazynowych.")

with st.container(border=True):
    col_c1, col_c2 = st.columns([2, 1])
    with col_c1:
        order_id_to_cancel = st.number_input("Wpisz ID zamówienia do anulowania", min_value=1, step=1, key="order_to_cancel_id")
    with col_c2:
        st.write("") # Alignment spacing
        st.write("")
        if st.button("🚨 Anuluj zamówienie", use_container_width=True, type="secondary"):
            with st.spinner("Przetwarzanie anulowania..."):
                cancel_res = APIClient.request("POST", f"/sales/{order_id_to_cancel}/cancel")
                if cancel_res.status_code == 200:
                    st.success(f"Pomyślnie anulowano i wycofano zamówienie o ID {order_id_to_cancel}!")
                else:
                    try:
                        err_msg = cancel_res.json().get("detail", "Błąd anulowania")
                    except Exception:
                        err_msg = cancel_res.text
                    st.error(f"Odrzucenie operacji: {err_msg}")
