# Konfiguracja bazy danych Oracle

Ten dokument opisuje, jak postawić bazę danych Oracle od zera, wgrać model fizyczny oraz triggery i procedury składowane, a także jak diagnozować najczęstsze problemy napotkane przy stawianiu tego środowiska.

Instrukcja zakłada Windows + Docker Desktop, ale kroki działają analogicznie na macOS/Linuksie (różni się tylko składnia poleceń powłoki).

Po wykonaniu tej instrukcji wróć do [README.md](README.md), aby skonfigurować i uruchomić backend/frontend.

---

## Spis treści

1. [Postawienie bazy danych Oracle od zera](#1-postawienie-bazy-danych-oracle-od-zera)
2. [Wgranie skryptów SQL (tabele, triggery, procedury)](#2-wgranie-skryptów-sql-tabele-triggery-procedury)
3. [Rozwiązywanie problemów (FAQ)](#3-rozwiązywanie-problemów-faq)

---

## 1. Postawienie bazy danych Oracle od zera

Najprostsza droga to **Oracle Database Free w Dockerze** — darmowy, oficjalny obraz, bez rejestracji konta Oracle, jedna komenda do uruchomienia.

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

Zostaw jednak co najmniej jednego pracownika do logowania do aplikacji — patrz sekcja „Konta testowe” w [README.md](README.md).

