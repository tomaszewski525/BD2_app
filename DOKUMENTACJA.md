# Dokumentacja Projektu: System Zarządzania ArtStore & Warsztaty Artystyczne

Niniejszy dokument przedstawia kompletną techniczną i biznesową dokumentację systemu **ArtStore & Warsztaty Artystyczne** – zintegrowanego rozwiązania klasy ERP/CRM dedykowanego sklepom malarskim oraz organizatorom warsztatów artystycznych.

System zbudowano w oparciu o architekturę rozproszoną (pełen stos full-stack), która łączy wysokowydajny backend w technologii **FastAPI** oraz interaktywny frontend na bazie **Streamlit**.

---

## 🏗️ 1. Architektura Systemu

Aplikacja składa się z dwóch niezależnych warstw połączonych protokołem HTTP (REST API):

```
+---------------------------------------+
|        STREAMLIT FRONTEND             |  <-- Port 3000 (Streamlit App)
|  Interfejs użytkownika, logowanie,    |
|  formularze, dynamiczne wykresy Recharts|
+---------------------------------------+
                   |
             Zapytania API
                   |
                   v
+---------------------------------------+
|         FASTAPI BACKEND               |  <-- Port 8000 (Uvicorn REST API)
|  Kontrola uwierzytelnienia JWT, RBAC,  |
|  routing API, walidacja Pydantic      |
+---------------------------------------+
                   |
        Sesja / Pula połączeń
                   |
                   v
+-------------------------------------------+
|               ORACLE DB                   |
| 1. Tryb Produkcyjny: Fizyczny Oracle SQL  |
| 2. Tryb Symulacji: Stateful Mock Engine   |
+-------------------------------------------+
```

### 🔹 Front-end (Streamlit)
* **Lokalizacja kodu:** `/frontend`
* **Silnik uruchomieniowy:** Streamlit (Python)
* **Port zewnętrzny:** `3000`
* **Główny plik wejściowy:** `frontend/app.py`
* **Klient API:** `frontend/api_client.py` – zawiera ujednolicone metody do wykonywania autoryzowanych zapytań (z nagłówkiem Bearer JWT).
* **Ekran boczny (Sidebar Navigator):** Filtruje dostęp do określonych zakładek Streamlit na podstawie roli zalogowanego pracownika.

### 🔹 Back-end (FastAPI)
* **Lokalizacja kodu:** `/backend`
* **Silnik uruchomieniowy:** FastAPI + Uvicorn (Python 3.9+)
* **Port wewnętrzny:** `8000`
* **Główny wejściowy punkt wejścia:** `backend/app/main.py`
* **Sercem routingu:** Odpowiedzialne za poszczególne domeny routery w `/backend/app/routers/`
* **Uwierzytelnianie:** Tokeny JWT (JSON Web Tokens) asynchronicznie sprawdzane w `backend/app/auth.py`.

---

## 🗄️ 2. Warstwa Bazy Danych i Tryb Dualny

System posiada niezwykle elastyczną warstwę dostępu do danych, oferując **dwa wzajemnie wymienne tryby pracy**:

### Tryb 1: Symulacja Bazy Danych (Simulation Mode - Domyślny)
Umożliwia pełne testowanie i uruchamianie aplikacji w środowiskach bez skonfigurowanego fizycznego serwera Oracle Database (np. lokalne kontenery deweloperskie, piaskownice). 
* Zaimplementowany w `backend/app/database/connection.py`.
* Symuluje zachowanie biblioteki `oracledb` (w tym obiekty typu LOB, kursory wyjściowe, kolekcje Oracle).
* Przechowuje stan danych w pamięci aplikacji (`MOCK_DATA`), odpowiednio reagując na polecenia SQL, transakcje oraz symulując dedykowane procedury składowane (PL/SQL).

### Tryb 2: Fizyczna Baza Danych Oracle (Production Mode)
Gdy zmienna środowiskowa `SIMULATE_DB` jest ustawiona na `"false"`, system nawiązuje natywne połączenie z serwerem Oracle przy użyciu oficjalnego sterownika `oracledb`.
* Tworzy zoptymalizowaną pulę połączeń (`ConnectionPool`).
* Obsługuje błędy bazodanowe dedykowanym handlerem `handle_oracle_error`.
* Wywołuje skompilowane na bazie danych procedury i funkcje wywołując natywne instrukcje PL/SQL.

---

## 🔑 3. Kontrola Dostępu Oparta na Rolach (RBAC)

Weryfikacja ról odbywa się na poziomie API FastAPI przy użyciu zależności (Dependencies) `RequireRole(allowed_roles)`. System rozróżnia 4 główne stanowiska pracownicze o następujących poziomach dostępów:

| Stanowisko (Rola) | Dostępne Moduły w Streamlit | Uprawnienia API | Główny użytkownik testowy |
| :--- | :--- | :--- | :--- |
| **Administrator** | Wszystkie (Katalog, Sprzedaż, Warsztaty, Dostawy, Magazyn, Kadry, Dashboardy) | Odczyt + Zapis we wszystkich domenach, zarządzanie kadrami (`/hr`) | `admin@artstore.com` |
| **Sprzedawca** | Sprzedaż, Klienci, Katalog Asortymentu, Częściowy dostęp do Raportów | `/sales` (Zapis), `/assortment` (Odczyt), `/reports` | `sprzedawca@artstore.com` |
| **Magazynier** | Dostawy, Magazyn, Katalog Asortymentu, Raporty magazynowe | `/deliveries` (Zapis), `/warehouse` (Zapis), `/reports` | `magazynier@artstore.com` |
| **Koordynator warsztatów** | Obsługa uczestników, Warsztaty, Kadry (tylko podgląd), Raporty warsztatowe | `/workshops` (Zapis), `/uczestnicy` (Zapis), `/reports` | `koordynator@artstore.com` |

---

## 🛠️ 4. Opis Modułów i Widoków (Frontend Pages)

### 🏡 Strona Główna (`01_Strona_Glowna.py`)
Centralny punkt startowy aplikacji zawierający:
* Formularz logowania pracownika (wymaga unikalnego adresu e-mail).
* Wizualną kartę zalogowanego profilu (imię, nazwisko, stanowisko, e-mail).
* Przegląd uprawnień przypisanych do danej roli.

### 🛒 Sprzedaż i Klienci (`02_Sprzedaz.py`)
Umożliwia wystawianie zamówień klientom oraz zarządzanie bazą kontrahentów.
* Formularz dodawania nowego klienta z walidacją numeru telefonu i e-maila.
* Kreator koszyka zakupowego generujący fakturę sprzedaży w oparciu o wywołanie procedury `proc_wystaw_zamowienie_sprzedazy`.
* Tabela historycznych zamówień.

### 🙋‍♂️ Obsługa Uczestników (`03_Uczestnicy.py`)
Zarządzanie rezerwacjami miejsc na warsztatach artystycznych.
* Zapisywanie uczestników na aktywne edycje warsztatów (`proc_zapisz_uczestnika`).
* Lista uczestników z podziałem na grupy warsztatowe.
* Szybka zmiana statusu rezerwacji (np. z *aktywny* na *anulowany* lub *ukończony*).

### 📦 Dostawy Towarów (`04_Dostawy.py`)
Zarządzanie dostawami produktów od dostawców zewnętrznych.
* Tworzenie nowych dostaw w statusie "Wprowadzona".
* Zatwierdzanie dostawy (wywołanie procedury `proc_przyjmij_dostawe`), co powoduje automatyczne zwiększenie stanu magazynowego powiązanych produktów.

### 🏢 Stan Magazynowy (`04_Magazyn.py`)
* Podgląd aktualnych stanów magazynowych na żywo.
* Wizualne oznaczenie produktów, których ilość spadła poniżej zdefiniowanego stanu minimalnego (`min_ilosc`).
* Moduł ręcznego rezerwowania materiałów pod planowane zajęcia warsztatowe przy użyciu procedury `proc_zarezerwuj_materialy`.

### 🎭 Zarządzanie Warsztatami (`05_Warsztaty.py`)
Projektowanie i planowanie warsztatów.
* Spis tematów warsztatów (np. "Akwarela dla początkujących", "Rzeźba w glinie").
* Harmonogramowanie edycji (przypisanie instruktora, sali, ceny, dat, limitu miejsc).
* Zamknięcie / Archiwizacja edycji warsztatów za pomocą wywołania `proc_zakoncz_edycje`.

### 🏷️ Katalog Asortymentu (`06_Asortyment.py`)
Spis produktów oferowanych w sklepie artystycznym.
* Kartoteka towarów z podziałem na pędzle, farby, bloki rysunkowe itp.
* Zarządzanie wielopoziomowym drzewem kategorii (np. "Papier i Szkicowniki" -> "Materiały Malarskie").
* Przypisywanie unikalnych kodów SKU.

### 👥 Kadry (`07_Kadry.py`)
* Karty ewidencji kadrowej pracowników sklepu i instruktorów warsztatowych.
* Struktura hierarchii pracowniczej (powiązania raportowania do przełożonego).
* Podgląd danych kontaktowych i daty zatrudnienia (dostępne tylko dla Administratora i Koordynatora).

### 📈 Dashboard Zarządczy (`08_Dashboard_Zarzadczy.py`) & Raporty (`09_Raporty_Operacyjne.py`)
* Dynamiczne statystyki przychodów ze sprzedaży oraz obłożeń grup warsztatowych.
* Automatyczne raporty o niskich stanach magazynowych wymagających domówienia towaru.
* Wykresy typu bestseller (najczęściej kupowane artykuły).

---

## ⚙️ 5. Główne Procedury Składowane Oracle (PL/SQL API)

System wywołuje lub symuluje następujące procedury w celu zapewnienia spójności danych i transakcyjności:

1. **`proc_wystaw_zamowienie_sprzedazy(p_klient_id, p_lista_produktow, p_pracownik_id, out_zamowienie_id)`**
   * Sprawdza dostępność asortymentu w magazynie.
   * Tworzy rekord nagłówka zamówienia oraz powiązane rekordy pozycji zamówienia.
   * Aktualizuje stany magazynowe poprzez odjęcie sprzedanych towarów.

2. **`proc_przyjmij_dostawe(p_dostawa_id)`**
   * Zmienia status dostawy na "Pobrana".
   * Zwiększa fizyczne wolumeny produktów w tabeli `stan_magazynu`.

3. **`proc_zarezerwuj_materialy(p_warsztat_edycja_id, p_produkt_id, p_ilosc)`**
   * Blokuje określoną ilość artykułów na poczet warsztatów (`ilosc_rezerw`).
   * Chroni przed przypadkiem wyprzedania towarów potrzebnych dla uczestników zajęć.

4. **`proc_zakoncz_edycje(p_edycja_id)`**
   * Archiwizuje edycję warsztatową.
   * Zmienia statusy powiązanych rezerwacji uczestników na "ukończony".
   * Zwalnia niewykorzystane rezerwy materiałowe przypisane do edycji warsztatów.

5. **`proc_zapisz_uczestnika(p_edycja_id, p_uczestnik_id, out_status)`**
   * Weryfikuje limit osób dla danej edycji.
   * Tworzy rezerwację, jeśli są wolne miejsca; w przeciwnym razie zwraca informację o braku miejsc.

---

## 🛠️ 6. Instrukcja Konfiguracji i Uruchomienia

### Krok 1: Instalacja zależności Python
Zainstaluj biblioteki wymagane zarówno przez backend FastAPI, jak i frontend Streamlit:
```bash
pip install -r requirements.txt
```

### Krok 2: Konfiguracja środowiska
Utwórz plik `.env` w głównym katalogu projektu:
```env
# Tryb symulacji: "true" lub połączenie z fizyczną bazą Oracle: "false"
SIMULATE_DB="true"

# Dane logowania Oracle (tylko jeśli SIMULATE_DB="false")
DB_USER="TWOJ_USER"
DB_PASSWORD="TWOJE_HASLO"
DB_DSN="localhost:1521/ORCL"

# Adres URL backendu używany przez frontend
BACKEND_API_URL="http://localhost:8000/api"
```

### Krok 3: Uruchomienie aplikacji
Skorzystaj z orkiestratora Node.js skonfigurowanego w projekcie:
```bash
npm install
npm start
```
* **Backend** wystartuje na porcie `8000` (`http://localhost:8000`).
* **Frontend** wystartuje na porcie `3000` (`http://localhost:3000`).
