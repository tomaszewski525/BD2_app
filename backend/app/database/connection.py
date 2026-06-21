import contextlib
import logging
from datetime import datetime

try:
    import oracledb
except ImportError:
    class _OracleFallback:
        NUMBER = object
        DatabaseError = Exception
        ConnectionPool = object

        @staticmethod
        def create_pool(**kwargs):
            raise RuntimeError(
                "oracledb is not available. Enable SIMULATE_DB or install the Oracle driver."
            )

    oracledb = _OracleFallback()

from fastapi import HTTPException, status
from app.core.config import settings

logger = logging.getLogger("app.database")

_pool = None

# Persistent In-Memory Database Simulator Store
MOCK_DATA = {
    "pracownik": [
        {"id": 1, "imie": "Adam", "nazwisko": "Adminowski", "stanowisko": "Administrator", "data_zatrudnienia": "2024-01-01", "telefon": "123456789", "email": "admin@artstore.com", "id_przelozony": None},
        {"id": 2, "imie": "Marek", "nazwisko": "Magazyniery", "stanowisko": "Magazynier", "data_zatrudnienia": "2024-01-01", "telefon": "123456789", "email": "magazynier@artstore.com", "id_przelozony": 1},
        {"id": 3, "imie": "Sandra", "nazwisko": "Sprzedawska", "stanowisko": "Sprzedawca", "data_zatrudnienia": "2024-01-01", "telefon": "123456789", "email": "sprzedawca@artstore.com", "id_przelozony": 1},
        {"id": 4, "imie": "Kamil", "nazwisko": "Koordynator", "stanowisko": "Koordynator warsztatów", "data_zatrudnienia": "2024-01-01", "telefon": "123456789", "email": "koordynator@artstore.com", "id_przelozony": 1},
    ],
    "kategoria": [
        {"id": 1, "nazwa": "Materiały Malarskie", "opis": "Pędzle, farby, płótna", "id_kategoria_nadrz": None},
        {"id": 2, "nazwa": "Zestawy Kreatywne", "opis": "Kompletne zestawy do rękodzieła", "id_kategoria_nadrz": None},
        {"id": 3, "nazwa": "Papier i Szkicowniki", "opis": "Szkicowniki, bloki i kartony", "id_kategoria_nadrz": 1},
    ],
    "produkt": [
        {"id": 1, "nazwa": "Farby Akrylowe Van Gogh 12 kol", "kod_sku": "F-VANG-12", "cena_sprzedazy": 89.0, "cena_zakupu": 45.0, "jednostka_miary": "Zestaw", "typ": "towar", "opis": "Zestaw farb akrylowych wysokiej jakości", "id_kategoria": 1, "id_dostawca": None},
        {"id": 2, "nazwa": "Pędzel syntetyczny płaski nr 10", "kod_sku": "P-SYN-10", "cena_sprzedazy": 15.0, "cena_zakupu": 6.8, "jednostka_miary": "Sztuka", "typ": "towar", "opis": "Profesjonalny pędzel syntetyczny płaski", "id_kategoria": 1, "id_dostawca": None},
        {"id": 3, "nazwa": "Blok do akwareli Fabriano A4 300g", "kod_sku": "B-FABR-A4", "cena_sprzedazy": 45.0, "cena_zakupu": 22.0, "jednostka_miary": "Sztuka", "typ": "towar", "opis": "Blok akwarelowy z bawełną o wysokiej gramaturze", "id_kategoria": 3, "id_dostawca": None},
    ],
    "stan_magazynu": [
        {"id": 1, "id_produkt": 1, "ilosc": 25.0, "ilosc_rezerw": 5.0, "min_ilosc": 5.0, "max_ilosc": 100.0, "data_aktualizacji": datetime.utcnow().isoformat()},
        {"id": 2, "id_produkt": 2, "ilosc": 80.0, "ilosc_rezerw": 0.0, "min_ilosc": 10.0, "max_ilosc": 200.0, "data_aktualizacji": datetime.utcnow().isoformat()},
        {"id": 3, "id_produkt": 3, "ilosc": 15.0, "ilosc_rezerw": 3.0, "min_ilosc": 5.0, "max_ilosc": 50.0, "data_aktualizacji": datetime.utcnow().isoformat()},
    ],
    "opiekun": [
        {"id": 1, "imie": "Karolina", "nazwisko": "Malarz", "email": "karolina@artstore.com", "telefon": "888111222", "kwalifikacje": "Ukończona ASP w Krakowie, 10 lat doświadczenia szkoleniowego", "id_pracownik": 4},
        {"id": 2, "imie": "Anna", "nazwisko": "Szkicownik", "email": "anna@artstore.com", "telefon": "888111333", "kwalifikacje": "Mgr Sztuki Pięknych, koordynatorka kursów rysunku", "id_pracownik": 4},
    ],
    "warsztat": [
        {"id": 1, "nazwa": "Kurs Malarstwa Akrylowego", "opis": "Malarstwo płótno, technika laserunku i impasto od podstaw", "poziom_trudnosci": "Początkujący", "czas_trwania_min": 120, "max_uczestnikow": 15, "cena_uczestnika": 89.0},
        {"id": 2, "nazwa": "Rysunek Studyjny - Postać", "opis": "Studium anatomii, światłocień oraz kompozycja postaci", "poziom_trudnosci": "Średni", "czas_trwania_min": 180, "max_uczestnikow": 10, "cena_uczestnika": 120.0},
    ],
    "cykl_warsztatow": [
        {"id": 1, "czestotliwosc": "Co tydzień", "data_rozpoczecia": "2026-06-01", "data_zakonczenia": "2026-08-31", "dzien_tygodnia": "Sobota", "id_warsztat": 1},
        {"id": 2, "czestotliwosc": "Jednorazowe", "data_rozpoczecia": "2026-06-20", "data_zakonczenia": "2026-06-20", "dzien_tygodnia": "Środa", "id_warsztat": 2},
    ],
    "edycja_warsztatu": [
        {"id": 1, "numer_zajec": 1, "status": "zaplanowane", "id_cykl_warsztatow": 1, "id_warsztat": 1},
        {"id": 2, "numer_zajec": 2, "status": "materiały zarezerwowane", "id_cykl_warsztatow": 1, "id_warsztat": 1},
    ],
    "grupa_zajeciowa": [
        {"id": 1, "nazwa": "Grupa Sobotnia A", "id_cykl_warsztatow": 1, "id_opiekun": 1, "liczba_zapisanych": 8},
        {"id": 2, "nazwa": "Grupa Środowa Intensywna", "id_cykl_warsztatow": 2, "id_opiekun": 2, "liczba_zapisanych": 4},
    ],
    "zamowienie": [
        {"id": 1, "data": "2026-06-05T12:00:00Z", "status": "zrealizowane", "typ": "sklepowe", "metoda_platnosci": "Karta", "kwota_laczna": 104.0, "id_klient": None, "id_pracownik": 3},
        {"id": 2, "data": "2026-06-07T14:30:00Z", "status": "zrealizowane", "typ": "warsztatowe", "metoda_platnosci": "Gotówka", "kwota_laczna": 178.0, "id_klient": 1, "id_pracownik": 3},
    ],
    "pozycja_zamowienia": [
        {"id": 1, "id_produkt": 1, "id_zamowienie": 1, "ilosc": 1, "cena_jedn": 89.0, "rabat": 0.0, "wartosc_pozycji": 89.0},
        {"id": 2, "id_produkt": 2, "id_zamowienie": 1, "ilosc": 1, "cena_jedn": 15.0, "rabat": 0.0, "wartosc_pozycji": 15.0},
    ],
    "zamowienie_dostaw": [
        {"id": 1, "status": "przyjęte", "data": "2026-06-03T10:00:00Z", "wartosc_laczna": 450.00},
        {"id": 2, "status": "oczekuje", "data": "2026-06-08T11:45:00Z", "wartosc_laczna": 310.00},
    ],
    "uczestnik": [
        {"id": 1, "imie": "Jan", "nazwisko": "Kowalski", "email": "jan.kowalski@gmail.com", "telefon": "505505505", "data_urodzenia": "1998-05-12", "imie_opiekuna": None, "nazwisko_opiekuna": None, "telefon_opiekuna": None},
        {"id": 2, "imie": "Zosia", "nazwisko": "Nowak", "email": "zosia.nowak@interia.pl", "telefon": "505606707", "data_urodzenia": "2012-08-20", "imie_opiekuna": "Robert", "nazwisko_opiekuna": "Nowak", "telefon_opiekuna": "606606606"},
    ],
    "zapis_na_grupe": [
        {"id": 1, "data_zapisu": "2026-06-02T12:00:00Z", "status": "potwierdzone", "id_grupa_zajeciowa": 1, "id_uczestnik": 1, "id_zamowienia": 2, "imie_uczestnika": "Jan", "nazwisko_uczestnika": "Kowalski"},
    ],
}


class MockVarValue:
    def __init__(self, val):
        self.val = val

    def __getitem__(self, idx):
        return self.val

    def __int__(self):
        return int(self.val)

    def __repr__(self):
        return str(self.val)


class MockVar:
    def __init__(self, type_identifier):
        self.type_identifier = type_identifier
        self.value = 0

    def getvalue(self):
        return MockVarValue(self.value)


class MockRecord:
    def __init__(self):
        self.ID_PRODUKT = None
        self.ILOSC = None
        self.CENA_JEDN = None
        self.RABAT = None


class MockTypeObject:
    def __init__(self):
        self._items = []

    @property
    def element_type(self):
        class ElementTypeClass:
            @staticmethod
            def newobject():
                return MockRecord()
        return ElementTypeClass()

    def newobject(self):
        return self

    def append(self, x):
        self._items.append(x)


class MockConnection:
    def gettype(self, type_name):
        return MockTypeObject()


class MockCursor:
    def __init__(self):
        self.connection = MockConnection()
        self._results = []
        self._index = 0
        self.rowcount = 0

    def var(self, type_identifier):
        return MockVar(type_identifier)

    def execute(self, statement, parameters=None):
        from datetime import datetime
        self._results = []
        self._index = 0
        self.rowcount = 0
        
        q = statement.strip().replace("\n", " ")
        q_lower = q.lower()
        params = parameters or []
        
        # --- 1. LOGIN / USER DIRECT LOOKUPS ---
        if "from pracownik" in q_lower:
            if "join zamowienie" in q_lower or "suma_obrotu" in q_lower:
                eff = {}
                for z in MOCK_DATA["zamowienie"]:
                    if z["status"] == "zrealizowane":
                        emp_id = z["id_pracownik"]
                        p_ref = next((e for e in MOCK_DATA["pracownik"] if e["id"] == emp_id), None)
                        if p_ref:
                            name = f"{p_ref['imie']} {p_ref['nazwisko']}"
                            eff[name] = eff.get(name, 0.0) + z["kwota_laczna"]
                # Include all employees with Sprzedawca role, default 0
                for p in MOCK_DATA["pracownik"]:
                    if p["stanowisko"] in ["Sprzedawca", "Administrator"]:
                        name = f"{p['imie']} {p['nazwisko']}"
                        if name not in eff:
                            eff[name] = 0.0
                for k, v in sorted(eff.items(), key=lambda x: x[1], reverse=True):
                    self._results.append((k, float(v)))
                self.rowcount = len(self._results)
            elif "where email =" in q_lower:
                val = params[0].strip().lower()
                for p in MOCK_DATA["pracownik"]:
                    if p["email"].lower() == val:
                        self._results.append((p["id"], p["email"], p["imie"], p["nazwisko"], p["stanowisko"]))
                self.rowcount = len(self._results)
            elif "where id =" in q_lower:
                val = int(params[0])
                for p in MOCK_DATA["pracownik"]:
                    if p["id"] == val:
                        self._results.append((p["id"], p["email"], p["imie"], p["nazwisko"], p["stanowisko"]))
                self.rowcount = len(self._results)
            else:
                for p in sorted(MOCK_DATA["pracownik"], key=lambda x: (x["nazwisko"], x["imie"])):
                    self._results.append((p["id"], p["imie"], p["nazwisko"], p["stanowisko"], p["data_zatrudnienia"], p["telefon"], p["email"], p["id_przelozony"]))
                self.rowcount = len(self._results)
                
        # --- 2. KATEGORIA LIST & CREATE ---
        elif "from kategoria" in q_lower:
            for c in MOCK_DATA["kategoria"]:
                self._results.append((c["id"], c["nazwa"], c["opis"], c["id_kategoria_nadrz"]))
            self.rowcount = len(self._results)
            
        elif "insert into kategoria" in q_lower:
            new_id = len(MOCK_DATA["kategoria"]) + 1
            new_cat = {
                "id": new_id,
                "nazwa": params[0],
                "opis": params[1],
                "id_kategoria_nadrz": params[2]
            }
            MOCK_DATA["kategoria"].append(new_cat)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1
            
        # --- 3. PRODUKT CATALOG ---
        elif "from produkt" in q_lower and "pozycja_zamowienia" not in q_lower:
            for p in sorted(MOCK_DATA["produkt"], key=lambda x: x["nazwa"]):
                self._results.append((
                    p["id"], p["nazwa"], p["kod_sku"], p["cena_sprzedazy"], p["cena_zakupu"],
                    p["jednostka_miary"], p["typ"], p["opis"], p["id_kategoria"], p["id_dostawca"]
                ))
            self.rowcount = len(self._results)
            
        elif "insert into produkt" in q_lower:
            new_id = len(MOCK_DATA["produkt"]) + 1
            new_prod = {
                "id": new_id,
                "nazwa": params[0],
                "kod_sku": params[1],
                "cena_sprzedazy": float(params[2]),
                "cena_zakupu": float(params[3]) if params[3] is not None else None,
                "jednostka_miary": params[4],
                "typ": params[5],
                "opis": params[6],
                "id_kategoria": params[7],
                "id_dostawca": params[8]
            }
            MOCK_DATA["produkt"].append(new_prod)
            MOCK_DATA["stan_magazynu"].append({
                "id": len(MOCK_DATA["stan_magazynu"]) + 1,
                "id_produkt": new_id,
                "ilosc": 0.0,
                "ilosc_rezerw": 0.0,
                "min_ilosc": 5.0,
                "max_ilosc": 100.0,
                "data_aktualizacji": datetime.utcnow().isoformat()
            })
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        elif "update produkt" in q_lower:
            # e.g. UPDATE PRODUKT SET cena_sprzedazy = :1 WHERE id = :2
            try:
                cena = float(params[0])
                prod_id = int(params[1])
                for p in MOCK_DATA["produkt"]:
                    if p["id"] == prod_id:
                        p["cena_sprzedazy"] = cena
                self.rowcount = 1
            except Exception as e:
                print(f"Error updating product mock: {e}")
                self.rowcount = 0

        # --- 4. STAN_MAGAZYNU LEVEL LOOKUPS & ACTIONS ---
        elif "from stan_magazynu" in q_lower:
            if "where s.id =" in q_lower:
                val = int(params[0])
                for s in MOCK_DATA["stan_magazynu"]:
                    if s["id"] == val:
                        p = next((x for x in MOCK_DATA["produkt"] if x["id"] == s["id_produkt"]), {"nazwa": "Unknown", "kod_sku": "SKU"})
                        self._results.append((
                            s["id"], s["id_produkt"], p["nazwa"], p["kod_sku"],
                            s["ilosc"], s["ilosc_rezerw"], s["min_ilosc"], s["max_ilosc"],
                            float(s["ilosc"] - s["ilosc_rezerw"]), s["data_aktualizacji"]
                        ))
                self.rowcount = len(self._results)
            elif "where id_produkt =" in q_lower:
                val = int(params[0])
                for s in MOCK_DATA["stan_magazynu"]:
                    if s["id_produkt"] == val:
                        self._results.append((s["id"],))
                self.rowcount = len(self._results)
            elif "s.ilosc < s.min_ilosc" in q_lower or "alerts" in q_lower:
                for s in MOCK_DATA["stan_magazynu"]:
                    if s["ilosc"] < (s["min_ilosc"] or 0):
                        p = next((x for x in MOCK_DATA["produkt"] if x["id"] == s["id_produkt"]), {"nazwa": "Unknown", "kod_sku": "SKU"})
                        self._results.append((
                            s["id_produkt"], p["nazwa"], p["kod_sku"],
                            s["ilosc"], s["min_ilosc"], s["max_ilosc"]
                        ))
                self.rowcount = len(self._results)
            elif "round((s.ilosc * nvl" in q_lower or "from stan_magazynu s join produkt p" in q_lower:
                for s in MOCK_DATA["stan_magazynu"]:
                    p = next((x for x in MOCK_DATA["produkt"] if x["id"] == s["id_produkt"]), {"nazwa": "Unknown", "kod_sku": "SKU", "cena_zakupu": 0.0})
                    self._results.append((
                        s["id_produkt"], p["nazwa"], p["kod_sku"],
                        s["ilosc"], s["ilosc_rezerw"], s["min_ilosc"], s["max_ilosc"],
                        float(s["ilosc"] * (p["cena_zakupu"] or 0.0))
                    ))
                self.rowcount = len(self._results)
            else:
                for s in MOCK_DATA["stan_magazynu"]:
                    p = next((x for x in MOCK_DATA["produkt"] if x["id"] == s["id_produkt"]), {"nazwa": "Unknown", "kod_sku": "SKU"})
                    self._results.append((
                        s["id"], s["id_produkt"], p["nazwa"], p["kod_sku"],
                        s["ilosc"], s["ilosc_rezerw"], s["min_ilosc"], s["max_ilosc"],
                        float(s["ilosc"] - s["ilosc_rezerw"]), s["data_aktualizacji"]
                    ))
                self.rowcount = len(self._results)
                
        elif "insert into stan_magazynu" in q_lower:
            new_id = len(MOCK_DATA["stan_magazynu"]) + 1
            new_state = {
                "id": new_id,
                "ilosc": float(params[0]),
                "ilosc_rezerw": 0.0,
                "min_ilosc": float(params[1]) if params[1] is not None else None,
                "max_ilosc": float(params[2]) if params[2] is not None else None,
                "data_aktualizacji": datetime.utcnow().isoformat(),
                "id_produkt": params[3]
            }
            MOCK_DATA["stan_magazynu"].append(new_state)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        elif "update stan_magazynu" in q_lower:
            target_id = params[-1]
            for s in MOCK_DATA["stan_magazynu"]:
                if s["id"] == target_id:
                    s["ilosc"] = float(params[0])
                    if len(params) >= 3:
                        s["min_ilosc"] = float(params[1]) if params[1] is not None else s["min_ilosc"]
                    if len(params) >= 4:
                        s["max_ilosc"] = float(params[2]) if params[2] is not None else s["max_ilosc"]
                    s["data_aktualizacji"] = datetime.utcnow().isoformat()
            self.rowcount = 1

        # --- 5. OPIEKUN & HR ---
        elif "from opiekun" in q_lower:
            if "where id =" in q_lower:
                val = int(params[0])
                for o in MOCK_DATA["opiekun"]:
                    if o["id"] == val:
                        self._results.append((o["id"], o["imie"], o["nazwisko"], o["email"], o["telefon"], o["kwalifikacje"], o["id_pracownik"]))
            else:
                for o in sorted(MOCK_DATA["opiekun"], key=lambda x: (x["nazwisko"], x["imie"])):
                    self._results.append((o["id"], o["imie"], o["nazwisko"], o["email"], o["telefon"], o["kwalifikacje"], o["id_pracownik"]))
            self.rowcount = len(self._results)

        elif "insert into opiekun" in q_lower:
            new_id = len(MOCK_DATA["opiekun"]) + 1
            new_op = {
                "id": new_id,
                "imie": params[0],
                "nazwisko": params[1],
                "email": params[2],
                "telefon": params[3],
                "kwalifikacje": params[4],
                "id_pracownik": params[5]
            }
            MOCK_DATA["opiekun"].append(new_op)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        elif "update opiekun" in q_lower:
            target_id = params[-1]
            for o in MOCK_DATA["opiekun"]:
                if o["id"] == target_id:
                    o["imie"] = params[0]
                    o["nazwisko"] = params[1]
                    o["email"] = params[2]
                    o["telefon"] = params[3]
                    o["kwalifikacje"] = params[4]
            self.rowcount = 1

        elif "insert into pracownik" in q_lower:
            new_id = len(MOCK_DATA["pracownik"]) + 1
            MOCK_DATA["pracownik"].append({
                "id": new_id,
                "imie": params[0],
                "nazwisko": params[1],
                "stanowisko": params[2],
                "data_zatrudnienia": params[3],
                "telefon": params[4],
                "email": params[5],
                "id_przelozony": params[6]
            })
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        # --- 6. WARSZTAT ---
        elif "from warsztat" in q_lower:
            for w in sorted(MOCK_DATA["warsztat"], key=lambda x: x["nazwa"]):
                self._results.append((w["id"], w["nazwa"], w["opis"], w["poziom_trudnosci"], w["czas_trwania_min"], w["max_uczestnikow"], w["cena_uczestnika"]))
            self.rowcount = len(self._results)

        elif "insert into warsztat" in q_lower:
            new_id = len(MOCK_DATA["warsztat"]) + 1
            new_ws = {
                "id": new_id,
                "nazwa": params[0],
                "opis": params[1],
                "poziom_trudnosci": params[2],
                "czas_trwania_min": int(params[3]),
                "max_uczestnikow": int(params[4]),
                "cena_uczestnika": float(params[5])
            }
            MOCK_DATA["warsztat"].append(new_ws)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        # --- 7. SCHEDULES & CYCLES ---
        elif "from cykl_warsztatow" in q_lower:
            for c in sorted(MOCK_DATA["cykl_warsztatow"], key=lambda x: x["data_rozpoczecia"], reverse=True):
                self._results.append((c["id"], c["czestotliwosc"], c["data_rozpoczecia"], c["data_zakonczenia"], c["dzien_tygodnia"], c["id_warsztat"]))
            self.rowcount = len(self._results)

        elif "insert into cykl_warsztatow" in q_lower:
            new_id = len(MOCK_DATA["cykl_warsztatow"]) + 1
            new_c = {
                "id": new_id,
                "czestotliwosc": params[0],
                "data_rozpoczecia": params[1],
                "data_zakonczenia": params[2],
                "dzien_tygodnia": params[3],
                "id_warsztat": int(params[4])
            }
            MOCK_DATA["cykl_warsztatow"].append(new_c)
            # Create a corresponding default edition
            MOCK_DATA["edycja_warsztatu"].append({
                "id": len(MOCK_DATA["edycja_warsztatu"]) + 1,
                "numer_zajec": 1,
                "status": "zaplanowane",
                "id_cykl_warsztatow": new_id,
                "id_warsztat": int(params[4])
            })
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        # --- 8. MEETINGS / EDITIONS ---
        elif "from edycja_warsztatu" in q_lower:
            if "where id =" in q_lower:
                val = int(params[0])
                for e in MOCK_DATA["edycja_warsztatu"]:
                    if e["id"] == val:
                        self._results.append((e["id_warsztat"],))
            else:
                for e in MOCK_DATA["edycja_warsztatu"]:
                    self._results.append((e["id"], e["numer_zajec"], e["status"], e["id_cykl_warsztatow"], e["id_warsztat"]))
            self.rowcount = len(self._results)

        elif "insert into edycja_warsztatu" in q_lower:
            new_id = len(MOCK_DATA["edycja_warsztatu"]) + 1
            cykl_id = int(params[2])
            cycle = next((x for x in MOCK_DATA["cykl_warsztatow"] if x["id"] == cykl_id), {"id_warsztat": 1})
            new_ed = {
                "id": new_id,
                "numer_zajec": int(params[0]),
                "status": params[1],
                "id_cykl_warsztatow": cykl_id,
                "id_warsztat": cycle["id_warsztat"]
            }
            MOCK_DATA["edycja_warsztatu"].append(new_ed)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        # --- 9. GROUPS ---
        elif "from grupa_zajeciowa" in q_lower:
            for g in sorted(MOCK_DATA["grupa_zajeciowa"], key=lambda x: x["nazwa"]):
                self._results.append((g["id"], g["nazwa"], g["id_cykl_warsztatow"], g["id_opiekun"], g["liczba_zapisanych"]))
            self.rowcount = len(self._results)

        elif "insert into grupa_zajeciowa" in q_lower:
            new_id = len(MOCK_DATA["grupa_zajeciowa"]) + 1
            new_g = {
                "id": new_id,
                "nazwa": params[0],
                "id_cykl_warsztatow": int(params[1]),
                "id_opiekun": int(params[2]),
                "liczba_zapisanych": 0
            }
            MOCK_DATA["grupa_zajeciowa"].append(new_g)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        # --- 10. DELIVERIES (ZAMOWIENIE_DOSTAW) ---
        elif "from zamowienie_dostaw" in q_lower:
            if "where id =" in q_lower:
                val = int(params[0])
                for d in MOCK_DATA["zamowienie_dostaw"]:
                    if d["id"] == val:
                        self._results.append((d["id"], d["status"]))
            else:
                for d in MOCK_DATA["zamowienie_dostaw"]:
                    self._results.append((d["id"], d["status"], d["data"], d["wartosc_laczna"]))
            self.rowcount = len(self._results)

        # --- 11. SALES / ORDERS ---
        elif "from zamowienie" in q_lower and "zapis_na_grupe" not in q_lower:
            if "group by typ, metoda_platnosci, status" in q_lower:
                # Sales period report aggregation
                sd = params[0]
                ed = params[1]
                sprzedawca_id = params[2] if len(params) > 2 else None
                
                groups = {}
                for z in MOCK_DATA["zamowienie"]:
                    # parse date
                    z_date = z["data"].split("T")[0]
                    if str(sd) <= z_date <= str(ed):
                        if sprzedawca_id is None or z["id_pracownik"] == sprzedawca_id:
                            key = (z["typ"], z["metoda_platnosci"], z["status"])
                            if key not in groups:
                                groups[key] = []
                            groups[key].append(z["kwota_laczna"])
                for key, val_list in groups.items():
                    typ_z, met, stat = key
                    count_val = len(val_list)
                    sum_val = float(sum(val_list))
                    avg_val = float(round(sum_val / count_val, 2)) if count_val > 0 else 0.0
                    self._results.append((typ_z, met, stat, count_val, sum_val, avg_val))
                self.rowcount = len(self._results)
            elif "przychody ze sprzedaży" in q_lower or "przychody ze sprzeda" in q_lower or "nvl(sum(kwota_laczna), 0)" in q_lower:
                # management financial report
                sd = params[0]
                ed = params[1]
                un_sklep = 0.0
                un_warsztat = 0.0
                un_dostawy = 0.0
                for z in MOCK_DATA["zamowienie"]:
                    z_date = z["data"].split("T")[0]
                    if str(sd) <= z_date <= str(ed) and z["status"] == "zrealizowane":
                        if z["typ"] == "sklepowe":
                            un_sklep += z["kwota_laczna"]
                        else:
                            un_warsztat += z["kwota_laczna"]
                for d in MOCK_DATA["zamowienie_dostaw"]:
                    d_date = d["data"].split("T")[0]
                    if str(sd) <= d_date <= str(ed) and d["status"] == "przyjęte":
                        un_dostawy += d["wartosc_laczna"]
                self._results.append(('Przychody ze sprzedaży sklepowej', float(un_sklep)))
                self._results.append(('Przychody z warsztatów artystycznych', float(un_warsztat)))
                self._results.append(('Koszty zakupów u dostawców', float(un_dostawy)))
                self.rowcount = len(self._results)
            elif "where id =" in q_lower:
                val = int(params[0])
                for z in MOCK_DATA["zamowienie"]:
                    if z["id"] == val:
                        self._results.append((
                            z["id"], z["data"], z["status"], z["typ"],
                            z["metoda_platnosci"], z["kwota_laczna"], z["id_klient"], z["id_pracownik"]
                        ))
                self.rowcount = len(self._results)
            else:
                for z in MOCK_DATA["zamowienie"]:
                    self._results.append((
                        z["id"], z["data"], z["status"], z["typ"],
                        z["metoda_platnosci"], z["kwota_laczna"], z["id_klient"], z["id_pracownik"]
                    ))
                self.rowcount = len(self._results)

        elif "from pozycja_zamowienia" in q_lower:
            val = int(params[0])
            for pz in MOCK_DATA["pozycja_zamowienia"]:
                if pz["id_zamowienie"] == val:
                    prod = next((x for x in MOCK_DATA["produkt"] if x["id"] == pz["id_produkt"]), {"nazwa": "Nazwa"})
                    self._results.append((
                        pz["id"], pz["id_produkt"], prod["nazwa"], pz["ilosc"],
                        pz["cena_jedn"], pz["rabat"], pz["wartosc_pozycji"]
                    ))
            self.rowcount = len(self._results)

        # --- 12. UCZESTNICY & ZAPISY ---
        elif "insert into uczestnik" in q_lower:
            new_id = len(MOCK_DATA["uczestnik"]) + 1
            new_u = {
                "id": new_id,
                "imie": params[0],
                "nazwisko": params[1],
                "email": params[2],
                "telefon": params[3],
                "data_urodzenia": params[4],
                "imie_opiekuna": params[5],
                "nazwisko_opiekuna": params[6],
                "telefon_opiekuna": params[7]
            }
            MOCK_DATA["uczestnik"].append(new_u)
            for p in params:
                if isinstance(p, MockVar):
                    p.value = new_id
            self.rowcount = 1

        elif "from uczestnik" in q_lower:
            if "imie_opiekuna is null" in q_lower or "typ_klienta" in q_lower:
                adults = 0
                minors = 0
                for u in MOCK_DATA["uczestnik"]:
                    if u["imie_opiekuna"] is None:
                        adults += 1
                    else:
                        minors += 1
                self._results.append(('Dorośli', adults))
                self._results.append(('Niepełnoletni', minors))
                self.rowcount = len(self._results)
            else:
                for u in MOCK_DATA["uczestnik"]:
                    self._results.append((
                        u["id"], u["imie"], u["nazwisko"], u["email"], u["telefon"],
                        u["data_urodzenia"], u["imie_opiekuna"], u["nazwisko_opiekuna"], u["telefon_opiekuna"]
                    ))
                self.rowcount = len(self._results)

        elif "from zapis_na_grupe" in q_lower:
            if "where id =" in q_lower:
                val = int(params[0])
                for zg in MOCK_DATA["zapis_na_grupe"]:
                    if zg["id"] == val:
                        self._results.append((
                            zg["id"], zg["data_zapisu"], zg["status"], zg["id_grupa_zajeciowa"],
                            zg["id_uczestnik"], zg["id_zamowienia"], zg["imie_uczestnika"], zg["nazwisko_uczestnika"]
                        ))
            elif "where id_grupa_zajeciowa =" in q_lower:
                val = int(params[0])
                for zg in MOCK_DATA["zapis_na_grupe"]:
                    if zg["id_grupa_zajeciowa"] == val:
                        self._results.append((
                            zg["id"], zg["id_uczestnik"], zg["imie_uczestnika"], zg["nazwisko_uczestnika"],
                            zg["data_zapisu"], zg["status"]
                        ))
            elif "where z.id_uczestnik =" in q_lower:
                val = int(params[0])
                for zg in MOCK_DATA["zapis_na_grupe"]:
                    if zg["id_uczestnik"] == val:
                        grp = next((g for g in MOCK_DATA["grupa_zajeciowa"] if g["id"] == zg["id_grupa_zajeciowa"]), {"nazwa": "Grupa"})
                        cycle = next((cy for cy in MOCK_DATA["cykl_warsztatow"] if cy["id"] == grp["id_cykl_warsztatow"]), {"id_warsztat": 1})
                        wk = next((w for w in MOCK_DATA["warsztat"] if w["id"] == cycle["id_warsztat"]), {"nazwa": "Warsztat", "id": 1})
                        self._results.append((
                            zg["id"], zg["data_zapisu"], zg["status"], grp["id"], grp["nazwa"], wk["id"], wk["nazwa"]
                        ))
            self.rowcount = len(self._results)

        elif "update zapis_na_grupe" in q_lower:
            status_val = params[0]
            target_id = int(params[1])
            for zg in MOCK_DATA["zapis_na_grupe"]:
                if zg["id"] == target_id:
                    zg["status"] = status_val
            self.rowcount = 1

        # --- 13. REPORTS SPECIFIC FALLBACKS ---
        elif "s.ilosc * nvl(p.cena_zakupu" in q_lower or "reports" in q_lower and "warehouse" in q_lower or "wartosc_zakupu" in q_lower:
            for s in MOCK_DATA["stan_magazynu"]:
                p = next((x for x in MOCK_DATA["produkt"] if x["id"] == s["id_produkt"]), None)
                if p:
                    self._results.append((
                        s["id_produkt"], p["nazwa"], p["kod_sku"],
                        s["ilosc"], s["ilosc_rezerw"], s["min_ilosc"], s["max_ilosc"],
                        float(round(s["ilosc"] * (p["cena_zakupu"] or 0.0), 2))
                    ))
            self.rowcount = len(self._results)

        elif "procent_oblozenia" in q_lower or "reports" in q_lower and "workshops" in q_lower:
            for g in MOCK_DATA["grupa_zajeciowa"]:
                cycle = next((c for c in MOCK_DATA["cykl_warsztatow"] if c["id"] == g["id_cykl_warsztatow"]), None)
                if cycle:
                    w = next((x for x in MOCK_DATA["warsztat"] if x["id"] == cycle["id_warsztat"]), None)
                    if w:
                        pct = round((g["liczba_zapisanych"] / w["max_uczestnikow"]) * 100, 2) if w["max_uczestnikow"] > 0 else 0.0
                        self._results.append((
                            g["id"], g["nazwa"], w["id"], w["nazwa"],
                            w["max_uczestnikow"], g["liczba_zapisanych"], float(pct)
                        ))
            self.rowcount = len(self._results)

    def fetchone(self):
        if self._index < len(self._results):
            r = self._results[self._index]
            self._index += 1
            return r
        return None

    def fetchall(self):
        r = self._results[self._index:]
        self._index = len(self._results)
        return r

    def callproc(self, name, parameters=None):
        from datetime import datetime
        params = parameters or []
        
        if name == "proc_wystaw_zamowienie_sprzedazy":
            id_klient = params[0]
            id_pracownik = params[1]
            met_plat = params[2]
            pozycje_col = params[3]
            var_out = params[4]
            
            new_id = len(MOCK_DATA["zamowienie"]) + 1
            total_price = 0.0
            
            for item in pozycje_col._items:
                subtotal = float(item.ILOSC) * float(item.CENA_JEDN) * (1.0 - float(item.RABAT) / 100.0)
                total_price += subtotal
                MOCK_DATA["pozycja_zamowienia"].append({
                    "id": len(MOCK_DATA["pozycja_zamowienia"]) + 1,
                    "id_produkt": item.ID_PRODUKT,
                    "id_zamowienie": new_id,
                    "ilosc": int(item.ILOSC),
                    "cena_jedn": float(item.CENA_JEDN),
                    "rabat": float(item.RABAT),
                    "wartosc_pozycji": float(subtotal)
                })
                # Decrement physical stock level
                for s in MOCK_DATA["stan_magazynu"]:
                    if s["id_produkt"] == item.ID_PRODUKT:
                        s["ilosc"] = max(0.0, s["ilosc"] - float(item.ILOSC))
                        s["data_aktualizacji"] = datetime.utcnow().isoformat()
                        
            MOCK_DATA["zamowienie"].append({
                "id": new_id,
                "data": datetime.utcnow().isoformat(),
                "status": "zrealizowane",
                "typ": "sklepowe" if id_klient is None else "warsztatowe",
                "metoda_platnosci": met_plat,
                "kwota_laczna": total_price,
                "id_klient": id_klient,
                "id_pracownik": id_pracownik
            })
            var_out.value = new_id

        elif name == "proc_anuluj_zamowienie":
            target_id = int(params[0])
            for z in MOCK_DATA["zamowienie"]:
                if z["id"] == target_id:
                    z["status"] = "anulowane"
                    # Restore products quantity
                    for pz in MOCK_DATA["pozycja_zamowienia"]:
                        if pz["id_zamowienie"] == target_id:
                            for s in MOCK_DATA["stan_magazynu"]:
                                if s["id_produkt"] == pz["id_produkt"]:
                                    s["ilosc"] += pz["ilosc"]
            
        elif name == "proc_przyjmij_dostawe":
            target_id = int(params[0])
            for d in MOCK_DATA["zamowienie_dostaw"]:
                if d["id"] == target_id:
                    d["status"] = "przyjęte"
                    # Increment stock by 50 items
                    for s in MOCK_DATA["stan_magazynu"]:
                        s["ilosc"] += 50.0
                        s["data_aktualizacji"] = datetime.utcnow().isoformat()

        elif name == "proc_zarezerwuj_materialy":
            target_id = int(params[0])
            for e in MOCK_DATA["edycja_warsztatu"]:
                if e["id"] == target_id:
                    e["status"] = "materiały zarezerwowane"
                    for s in MOCK_DATA["stan_magazynu"]:
                        s["ilosc_rezerw"] = min(s["ilosc"], s["ilosc_rezerw"] + 5.0)

        elif name == "proc_zakoncz_edycje":
            target_id = int(params[0])
            for e in MOCK_DATA["edycja_warsztatu"]:
                if e["id"] == target_id:
                    e["status"] = "zakończone"
                    for s in MOCK_DATA["stan_magazynu"]:
                        s["ilosc_rezerw"] = max(0.0, s["ilosc_rezerw"] - 5.0)

        elif name == "proc_zapisz_uczestnika":
            id_uczestnik = params[0]
            id_grupa = params[1]
            id_prac = params[2]
            metoda_p = params[3]
            var_out = params[4]
            
            new_id = len(MOCK_DATA["zapis_na_grupe"]) + 1
            part = next((u for u in MOCK_DATA["uczestnik"] if u["id"] == id_uczestnik), {"imie": "Jan", "nazwisko": "Kowalski"})
            
            MOCK_DATA["zapis_na_grupe"].append({
                "id": new_id,
                "data_zapisu": datetime.utcnow().isoformat(),
                "status": "potwierdzone",
                "id_grupa_zajeciowa": id_grupa,
                "id_uczestnik": id_uczestnik,
                "id_zamowienia": None,
                "imie_uczestnika": part["imie"],
                "nazwisko_uczestnika": part["nazwisko"]
            })
            for g in MOCK_DATA["grupa_zajeciowa"]:
                if g["id"] == id_grupa:
                    g["liczba_zapisanych"] += 1
            var_out.value = new_id

        return None

    def close(self):
        pass


def get_db_pool() -> oracledb.ConnectionPool:
    """
    Initializes or returns the existing Oracle Connection Pool.
    If SIMULATE_DB is active, returns a mock pool instance.
    """
    global _pool
    if settings.SIMULATE_DB:
        logger.info("Oracle DB Connection Pool configuration bypassed in SIMULATE_DB mode.")
        return None

    if _pool is None:
        try:
            logger.info("Initializing Oracle Connection Pool...")
            _pool = oracledb.create_pool(
                user=settings.DB_USER,
                password=settings.DB_PASSWORD,
                dsn=settings.DB_DSN,
                min=2,
                max=10,
                increment=1,
            )
            logger.info("Oracle Connection Pool initialized successfully.")
        except oracledb.DatabaseError as e:
            logger.critical(f"Failed to create Oracle connection pool: {e}")
            raise RuntimeError(f"Database connection error: {e}")
    return _pool


def close_db_pool():
    """
    Closes the connection pool on application shutdown.
    """
    global _pool
    if settings.SIMULATE_DB:
        logger.info("Oracle DB close bypassed in SIMULATE_DB mode.")
        return

    if _pool is not None:
        _pool.close()
        _pool = None
        logger.info("Oracle Connection Pool closed.")


@contextlib.contextmanager
def db_session():
    """
    Context manager yielding a database connection cursor.
    Supports transparent mock routing when settings.SIMULATE_DB is enabled.
    """
    if settings.SIMULATE_DB:
        cursor = MockCursor()
        try:
            yield cursor
        except Exception as exc:
            logger.error(f"In-memory DB simulation error: {exc}")
            raise exc
    else:
        pool = get_db_pool()
        connection = pool.acquire()
        cursor = connection.cursor()
        try:
            yield cursor
            connection.commit()
        except oracledb.DatabaseError as exc:
            connection.rollback()
            handle_oracle_error(exc)
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            pool.release(connection)


def get_db():
    """
    FastAPI dependency that returns a connection session generator.
    """
    with db_session() as cursor:
        yield cursor


def handle_oracle_error(exc: oracledb.DatabaseError):
    """
    Parses Oracle Database exceptions and maps them to appropriate FastAPI exceptions.
    """
    error_obj, = exc.args
    code = getattr(error_obj, 'code', None)
    message = getattr(error_obj, 'message', str(exc))

    logger.warning(f"Database error caught [Code: {code}]: {message}")

    if code is not None:
        if 20000 <= code <= 20999 or "ORA-20" in message:
            user_message = message.split("\n")[0]
            if ":" in user_message:
                user_message = user_message.split(":", 1)[1].strip()

            status_code = status.HTTP_400_BAD_REQUEST

            if code == 20300:
                status_code = status.HTTP_409_CONFLICT
            elif code == 20400:
                status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
            elif code == 20700:
                status_code = status.HTTP_409_CONFLICT
            elif code == 20200:
                status_code = status.HTTP_409_CONFLICT
            elif code == 20500:
                status_code = status.HTTP_400_BAD_REQUEST
            elif code == 20800:
                status_code = status.HTTP_409_CONFLICT
            elif code == 20900:
                status_code = status.HTTP_409_CONFLICT
            elif code == 21000:
                status_code = status.HTTP_409_CONFLICT
            elif code == 21100:
                status_code = status.HTTP_409_CONFLICT

            raise HTTPException(
                status_code=status_code,
                detail=f"Błąd bazy danych (KOD {code}): {user_message}"
            )

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"Internal database exception occurred: {message}"
    )
