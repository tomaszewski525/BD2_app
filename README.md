# Sklep Malarski & Warsztaty Artystyczne

System zarządzania sklepem z artykułami malarskimi i warsztatami artystycznymi. Projekt łączy bazę danych **Oracle** (model relacyjny, triggery, procedury składowane PL/SQL) z aplikacją full-stack: backendem **FastAPI** (Python) i frontendem **Streamlit** (Python).

---

## 🏗️ Architektura

- **Baza danych (Oracle)**: 20 tabel modelu fizycznego, 34 triggery (synchronizacyjne i walidacyjne), 6 procedur biznesowych, 2 funkcje pomocnicze, typ kolekcji `T_POZYCJE_TABLE`. Cała logika transakcyjna (sprzedaż, dostawy, zapisy na warsztaty) jest zrealizowana w PL/SQL, nie w aplikacji.
- **Backend (FastAPI)**: REST API, autoryzacja JWT, łączy się z bazą przez sterownik `oracledb` i wywołuje procedury składowane. (domyślny port: `8000`)
- **Frontend (Streamlit)**: interfejsy dla modułów Sprzedaż, Dostawy, Magazyn, Asortyment, Warsztaty, Kadry, Raporty. (domyślny port: `3000`)

---

## 📋 Spis treści

1. [Postawienie bazy danych Oracle od zera](#1-postawienie-bazy-danych-oracle-od-zera)
2. [Wgranie skryptów SQL (tabele, triggery, procedury)](#2-wgranie-skryptów-sql-tabele-triggery-procedury)
3. [Konfiguracja i uruchomienie backendu](#3-konfiguracja-i-uruchomienie-backendu)
4. [Uruchomienie frontendu](#4-uruchomienie-frontendu)
5. [Tryb symulacji bazy (SIMULATE_DB)](#5-tryb-symulacji-bazy-simulate_db)
6. [Rozwiązywanie problemów (FAQ)](#6-rozwiązywanie-problemów-faq)
7. [Konta testowe](#7-konta-testowe)

---

## 1. Postawienie bazy danych Oracle od zera

Najprostsza droga to **Oracle Database Free w Dockerze** — darmowy, oficjalny obraz, bez rejestracji konta Oracle, jedna komenda do uruchomienia. Instrukcja zakłada Windows + Docker Desktop, ale działa analogicznie na macOS/Linuksie.

### 1.1. Uruchom kontener z bazą

```powershell
docker run -d --name oracle-free -p 1521:1521 -e ORACLE_PASSWORD=Haslo123 gvenzl/oracle-free:23-slim
```

> ⚠️ Zmienna **musi** nazywać się `ORACLE_PASSWORD` (nie `ORACLE_PWD` — starsze przykłady w internecie używają tej nazwy, ale ten obraz jej nie obsługuje i kontener nie wystartuje). Podmień `Haslo123` na własne hasło i zapamiętaj je — będzie potrzebne wielokrotnie.

Pierwsze uruchomienie trwa **2–5 minut** (baza inicjalizuje się od zera). Sprawdź postęp:

```powershell
docker logs -f oracle-free
```

Czekaj, aż pojawi się:

```
#########################
DATABASE IS READY TO USE!
#########################
```

Następnie `Ctrl+C`, żeby wyjść z podglądu logów (kontener nadal działa w tle).

### 1.2. Sprawdź, że kontener działa

```powershell
docker ps
```

Powinieneś zobaczyć `oracle-free` ze statusem `Up` i portem `0.0.0.0:1521->1521/tcp`.

### 1.3. Stwórz dedykowany schemat projektu

Nie pracujemy bezpośrednio jako `SYSTEM`. Połącz się do kontenera (SQL*Plus jest już w nim zainstalowane):

```powershell
docker exec -it oracle-free sqlplus system/Haslo123@//localhost:1521/FREEPDB1
```

Na prompt `SQL>` wpisz:

```sql
CREATE USER sklep_malarski IDENTIFIED BY Haslo123;
GRANT CONNECT, RESOURCE, DBA TO sklep_malarski;
ALTER USER sklep_malarski QUOTA UNLIMITED ON USERS;
EXIT;
```

> `GRANT DBA` to uproszczenie wygodne na czas pracy projektowej/nauki — wystarczające dla potrzeb tego projektu.

### 1.4. Zarządzanie kontenerem na co dzień

| Czynność | Komenda |
|---|---|
| Zatrzymać bazę (dane zostają) | `docker stop oracle-free` |
| Uruchomić ponownie | `docker start oracle-free` |
| Sprawdzić czy działa | `docker ps` |
| Podejrzeć logi | `docker logs -f oracle-free` |
| **Usunąć bazę CAŁKOWICIE** (utrata danych!) | `docker rm -f oracle-free` |

---

## 2. Wgranie skryptów SQL (tabele, triggery, procedury)

Skrypty znajdują się w katalogu `skrypty/` (model fizyczny) oraz w katalogu głównym repozytorium (`01_schema_i_triggery.sql`, `02_procedury_i_funkcje.sql`). Wgrywane są **w ściśle określonej kolejności**, ponieważ każdy kolejny skrypt zakłada istnienie obiektów z poprzedniego:

1. `CREATE.sql` — model fizyczny: 20 tabel, klucze, indeksy, ograniczenia.
2. `01_schema_i_triggery.sql` — brakujące kolumny denormalizacyjne, sekwencje, triggery generujące klucze główne, triggery synchronizacyjne i walidacyjne.
3. `02_procedury_i_funkcje.sql` — typ kolekcji `T_POZYCJE_TABLE`, funkcje pomocnicze, 6 procedur biznesowych.
4. *(opcjonalnie)* `dane-testowe.sql` — przykładowe dane.

### 2.1. Skopiuj pliki do kontenera

W folderze ze skryptami (PowerShell):

```powershell
docker cp CREATE.sql oracle-free:/tmp/CREATE.sql
docker cp 01_schema_i_triggery.sql oracle-free:/tmp/01_schema_i_triggery.sql
docker cp 02_procedury_i_funkcje.sql oracle-free:/tmp/02_procedury_i_funkcje.sql
```

### 2.2. Połącz się jako użytkownik projektu i uruchom skrypty

```powershell
docker exec -it oracle-free sqlplus sklep_malarski/Haslo123@//localhost:1521/FREEPDB1
```

Na prompt `SQL>`, **po kolei**, czekając aż każdy się zakończy:

```sql
@/tmp/CREATE.sql
```
```sql
@/tmp/01_schema_i_triggery.sql
```
```sql
@/tmp/02_procedury_i_funkcje.sql
```

> ⚠️ **Nigdy nie wklejaj wieloliniowych bloków PL/SQL (`DECLARE...BEGIN...END;`) bezpośrednio do okna SQL*Plus na Windows** — terminal czasem gubi pierwszą linię przy wklejaniu, co psuje cały blok (objaw: `PLS-00201: identifier ... must be declared`, mimo poprawnego kodu). Zawsze zapisz taki blok do pliku `.sql`, skopiuj go do kontenera (`docker cp`) i uruchom przez `@/tmp/plik.sql`.

### 2.3. Zweryfikuj, że wszystko się skompilowało bez błędów

`CREATE OR REPLACE PROCEDURE/FUNCTION/TRIGGER` w SQL*Plus **zawsze** wypisuje komunikat sukcesu, nawet jeśli wewnątrz jest błąd kompilacji. Jedyny wiarygodny test:

```sql
SELECT object_name, object_type, status
FROM user_objects
WHERE status != 'VALID'
ORDER BY object_type, object_name;
```

Wynik `no rows selected` oznacza, że wszystkie 20 tabel, sekwencje, 34 triggery, typ kolekcji, funkcje i procedury skompilowały się poprawnie.

### 2.4. Szybki test end-to-end procedury sprzedaży (opcjonalnie, zalecane)

Dane minimalne:

```sql
INSERT INTO KATEGORIA (nazwa) VALUES ('Test');
INSERT INTO PRACOWNIK (imie, nazwisko, stanowisko, data_zatrudnienia, email)
VALUES ('Jan', 'Testowy', 'Sprzedawca', SYSDATE, 'jan.test@test.pl');
INSERT INTO PRODUKT (nazwa, cena_sprzedazy, jednostka_miary, typ, id_kategoria)
VALUES ('Produkt testowy', 10.00, 'szt', 'towar', (SELECT id FROM KATEGORIA WHERE nazwa='Test'));
INSERT INTO STAN_MAGAZYNU (ilosc, ilosc_rezerw, data_aktualizacji, id_produkt)
VALUES (100, 0, SYSTIMESTAMP, (SELECT id FROM PRODUKT WHERE nazwa='Produkt testowy'));
INSERT INTO KLIENT (imie, nazwisko, data_rejestracji) VALUES ('Anna', 'Testowa', SYSDATE);
COMMIT;
```

Zapisz poniższy blok jako plik `test_proc.sql` (nie wklejaj bezpośrednio — patrz ostrzeżenie wyżej), skopiuj do kontenera (`docker cp test_proc.sql oracle-free:/tmp/test_proc.sql`) i uruchom przez `@/tmp/test_proc.sql`:

```sql
SET SERVEROUTPUT ON;

DECLARE
    v_pozycje t_pozycje_table := t_pozycje_table();
    v_id_zamowienia NUMBER;
    v_id_pracownik NUMBER;
    v_id_produkt NUMBER;
    v_id_klient NUMBER;
BEGIN
    SELECT id INTO v_id_pracownik FROM PRACOWNIK WHERE email = 'jan.test@test.pl';
    SELECT id INTO v_id_produkt FROM PRODUKT WHERE nazwa = 'Produkt testowy';
    SELECT id INTO v_id_klient FROM KLIENT WHERE nazwisko = 'Testowa';

    v_pozycje.EXTEND;
    v_pozycje(1) := t_pozycja_rec(v_id_produkt, 3, 10.00, 0);

    proc_wystaw_zamowienie_sprzedazy(
        p_id_klient => v_id_klient,
        p_id_pracownik => v_id_pracownik,
        p_metoda_platnosci => 'Karta',
        p_pozycje => v_pozycje,
        p_id_zamowienia => v_id_zamowienia
    );

    DBMS_OUTPUT.PUT_LINE('Utworzono zamowienie id=' || v_id_zamowienia);
END;
/
```

Oczekiwany wynik: `Utworzono zamowienie id=1` i `PL/SQL procedure successfully completed.` Sprawdź efekt triggerów:

```sql
SELECT z.id, z.kwota_laczna, s.ilosc AS stan_magazynu
FROM ZAMOWIENIE z, STAN_MAGAZYNU s
WHERE z.id = 1 AND s.id_produkt = (SELECT id FROM PRODUKT WHERE nazwa='Produkt testowy');
```

Oczekiwany wynik: `kwota_laczna = 30`, `stan_magazynu = 97` (100 − 3 sprzedane).

Po teście wyczyść dane testowe przed startem właściwej pracy:

```sql
DELETE FROM POZYCJA_ZAMOWIENIA;
DELETE FROM ZAMOWIENIE;
DELETE FROM STAN_MAGAZYNU;
DELETE FROM PRODUKT;
DELETE FROM KLIENT;
DELETE FROM PRACOWNIK;
DELETE FROM KATEGORIA;
COMMIT;
```

Zostaw jednak co najmniej jednego pracownika do logowania do aplikacji — patrz [sekcja 7](#7-konta-testowe).

---

## 3. Konfiguracja i uruchomienie backendu

### 3.1. Plik `.env`

Skopiuj `.env.example` jako `.env` w katalogu głównym repozytorium i ustaw:

```env
SIMULATE_DB="false"
DB_USER="sklep_malarski"
DB_PASSWORD="Haslo123"
DB_DSN="localhost:1521/FREEPDB1"
BACKEND_API_URL="http://localhost:8000/api"
```

`localhost:1521` działa, ponieważ kontener Oracle wystawia port 1521 na hosta (`-p 1521:1521` przy starcie).

### 3.2. Stwórz wirtualne środowisko i zainstaluj zależności

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

> ⚠️ Używaj **`python -m pip`**, nie samego `pip` — jeśli na komputerze jest zainstalowanych kilka wersji Pythona, gołe `pip`/`python` w PATH mogą wskazywać na różne instalacje, co prowadzi do mylących błędów importu (patrz [FAQ](#6-rozwiązywanie-problemów-faq)).

Zweryfikuj, że `oracledb` faktycznie się zaimportuje w tym środowisku:

```powershell
python -c "import oracledb; print(oracledb.__version__)"
```

### 3.3. Uruchom backend

```powershell
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

W logach startowych szukaj:

```
Oracle Connection Pool initialized successfully.
Application startup complete.
```

Jeśli zamiast tego widzisz błąd — patrz [FAQ](#6-rozwiązywanie-problemów-faq).

### 3.4. Sprawdź działanie

Otwórz `http://localhost:8000/docs` — interaktywna dokumentacja Swagger UI. Przetestuj `POST /api/auth/login` z `username` = adresem e-mail istniejącego pracownika (patrz [sekcja 7](#7-konta-testowe)) i dowolnym `password` (hasło nie jest weryfikowane — patrz [sekcja 5](#5-tryb-symulacji-bazy-simulate_db)).

---

## 4. Uruchomienie frontendu

W nowym terminalu, z aktywnym tym samym `.venv`:

```powershell
streamlit run frontend/app.py --server.port 3000 --server.address 0.0.0.0
```

Frontend dostępny pod `http://localhost:3000`, komunikuje się z backendem przez `BACKEND_API_URL` z `.env`.

### Alternatywa: orkiestrator (uruchamia oba serwisy naraz)

```powershell
npm install
npm start
```

---

## 5. Tryb symulacji bazy (SIMULATE_DB)

Aplikacja ma dwa tryby pracy, przełączane zmienną `SIMULATE_DB` w `.env`:

| Tryb | `SIMULATE_DB` | Opis |
|---|---|---|
| **Symulacja** | `"true"` (domyślne) | Dane trzymane w pamięci Pythona (`MOCK_DATA`), logika triggerów/procedur odtworzona ręcznie w kodzie backendu. Przydatne do szybkiego podglądu UI bez stawiania bazy, **ale nie testuje rzeczywistej logiki PL/SQL**. |
| **Realna baza** | `"false"` | Backend łączy się z prawdziwym Oracle przez `oracledb`, wywołuje rzeczywiste procedury składowane. **To jest tryb właściwy dla oceny projektu** — logika biznesowa ma być w bazie danych, nie w aplikacji. |

Logowanie w obu trybach weryfikuje **wyłącznie adres e-mail** względem tabeli `PRACOWNIK` — pole `password` jest przyjmowane, ale nigdy nie sprawdzane (uproszczenie demonstracyjne, opisane wprost w `backend/app/auth.py`).

---

## 6. Rozwiązywanie problemów (FAQ)

### `ORACLE_PWD` nie działa, kontener się nie uruchamia
Ten obraz (`gvenzl/oracle-free`) wymaga zmiennej `ORACLE_PASSWORD`, nie `ORACLE_PWD`. Usuń kontener (`docker rm -f oracle-free`) i uruchom ponownie z poprawną nazwą zmiennej.

### `401 Niepoprawny login` mimo że pracownik istnieje w bazie
Sprawdź, czy `.env` jest faktycznie wczytywany — `config.py` musi zawierać `load_dotenv()` **przed** odczytem zmiennych przez `os.getenv(...)`. Bez tego wywołania `.env` jest całkowicie ignorowany, a aplikacja milcząco startuje z wartościami domyślnymi z kodu (`DB_DSN=localhost:1521/ORCL`, inny user). Objaw poboczny: backend startuje bez błędu, ale nigdy nie znajduje danych, które wstawiłeś do właściwej bazy.

### `500 Internal Server Error` przy logowaniu, w logach `oracledb is not available`
Pakiet `oracledb` nie zaimportował się poprawnie w danym środowisku Pythona — sprawdź `python -c "import oracledb"` bezpośrednio. Częsta przyczyna: niespójne `.venv` (patrz punkt niżej).

### `ImportError: cannot import name 'base_impl' from partially initialized module 'oracledb'`
Pliki `.pyd` w `site-packages/oracledb/` zostały zbudowane dla innej wersji Pythona niż ta, z której faktycznie korzysta `.venv` (rozszerzenia natywne są przypisane do konkretnej wersji ABI Pythona, np. `cp311` działa wyłącznie z Pythonem 3.11). Dzieje się tak, gdy na komputerze jest kilka instalacji Pythona, a `python`/`pip` w różnych oknach terminala wskazują na różne binarki. Rozwiązanie:

1. Sprawdź, które instalacje Pythona faktycznie masz: `where.exe python` (Windows) / `which -a python3` (Linux/macOS).
2. Usuń całe `.venv` i zbuduj je od nowa, konsekwentnie używając jednej, sprawdzonej instalacji.
3. Zawsze instaluj zależności przez `python -m pip install ...`, nie goły `pip install ...` — to gwarantuje użycie pip powiązanego z aktywnym interpreterem.
4. Po instalacji zweryfikuj zgodność: `python --version` oraz `python -m pip --version` powinny pokazywać tę samą wersję Pythona.

### `Remove-Item : Cannot remove item ... Katalog nie jest pusty` przy usuwaniu `.venv`
Jakiś proces Pythona nadal trzyma otwarte pliki w `.venv` (typowo: zombie-procesy po wielu uruchomieniach `uvicorn --reload`, który tworzy proces reloadera i workera). Zamknij wszystkie procesy Pythona przed usunięciem:

```powershell
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
Remove-Item -Recurse -Force .venv
```

### `ModuleNotFoundError: No module named 'email_validator'`
Pydantic wymaga osobnego pakietu do walidacji `EmailStr` (używanego w schematach uczestników/klientów). Doinstaluj:

```powershell
python -m pip install email-validator
```

(już dodane do `requirements.txt` w tym repozytorium)

### Trigger/procedura skompilowały się z błędem, ale SQL*Plus pokazał "created"
To normalne zachowanie `CREATE OR REPLACE` w SQL*Plus — zawsze sprawdzaj realny status przez zapytanie z [sekcji 2.3](#23-zweryfikuj-że-wszystko-się-skompilowało-bez-błędów).

### Blok PL/SQL wklejony do SQL*Plus zgłasza `PLS-00201: identifier ... must be declared`
Terminal (zwłaszcza Windows PowerShell) czasem gubi pierwszą linię przy wklejaniu wieloliniowego tekstu, przez co `DECLARE` znika i zmienne nigdy nie zostają zadeklarowane. Zawsze uruchamiaj bloki PL/SQL z pliku (`@/tmp/plik.sql`), nigdy nie wklejaj ich bezpośrednio do interaktywnej sesji.

---

## 7. Konta testowe

Logowanie weryfikuje wyłącznie adres e-mail względem tabeli `PRACOWNIK` (dowolne hasło przejdzie). Rola w systemie jest wyznaczana automatycznie na podstawie kolumny `stanowisko` (patrz `map_stanowisko_to_role` w `backend/app/auth.py`):

| Stanowisko zawiera | Przypisana rola |
|---|---|
| „admin”, „kierownik”, „dyrektor” | Administrator |
| „magazyn” | Magazynier |
| „koordynator”, „warsztat” | Koordynator warsztatów |
| (none z powyższych) | Sprzedawca (domyślna) |

Aby utworzyć pierwsze konto administratora po wgraniu skryptów (patrz [sekcja 2](#2-wgranie-skryptów-sql-tabele-triggery-procedury)):

```sql
INSERT INTO PRACOWNIK (imie, nazwisko, stanowisko, data_zatrudnienia, email)
VALUES ('Anna', 'Kowalska', 'Administrator', SYSDATE, 'admin@sklep.pl');
COMMIT;
```

Logowanie: **e-mail** `admin@sklep.pl`, **hasło** — dowolne.

Jeśli korzystasz z `dane-testowe.sql` z gotowym zestawem przykładowych pracowników, loguj się odpowiednim adresem e-mail z tego zestawu, zgodnie z tabelą stanowisk powyżej.

> ⚠️ **Konta z trybu symulacji (`SIMULATE_DB="true"`) nie istnieją w realnej bazie.** Gdy backend działa w trybie symulacji, w pamięci są wstępnie zaszyte przykładowe konta (np. `admin@artstore.com`, `sprzedawca@artstore.com`, `magazynier@artstore.com`, `koordynator@artstore.com` — patrz `MOCK_DATA` w `backend/app/database/connection.py`). Te adresy **nie zadziałają** po przełączeniu na `SIMULATE_DB="false"`, ponieważ wtedy logowanie sprawdza wyłącznie rzeczywistą tabelę `PRACOWNIK` w Oracle — trzeba tam mieć faktyczny rekord, np. utworzony jak wyżej.