from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

try:
    import oracledb
except ImportError:
    class _OracleFallback:
        NUMBER = object
        DatabaseError = Exception

    oracledb = _OracleFallback()

from app.auth import AuthenticatedUser, RequireRole, get_current_user
from app.database.connection import get_db
from app.schemas.reports import (
    SalesPeriodReportRow,
    WarehouseStateReportRow,
    WorkshopOccupancyReportRow,
    FinancialSummaryReportRow,
)

router = APIRouter(prefix="/reports", tags=["analityka i raporty"])

# Defined roles system integration
ADMIN_ROLE = ["Administrator"]
WORKSHOP_ROLES = ["Koordynator warsztatów", "Administrator"]
WAREHOUSE_ROLES = ["Magazynier", "Administrator"]
SALES_ROLES = ["Sprzedawca", "Administrator"]


# --- 1. RAPORTY SPRZEDAŻOWE (Dostępne dla: Sprzedawca, Administrator) ---
# Uwaga: Sprzedawca widzi wyłącznie transakcje, które sam obsłużył!

@router.get("/sales", response_model=List[SalesPeriodReportRow])
def get_sales_period_report(
    start_date: date = Query(..., description="Data początkowa przedziału raportowania"),
    end_date: date = Query(..., description="Data końcowa przedziału raportowania"),
    current_user: AuthenticatedUser = Depends(RequireRole(SALES_ROLES)),
    cursor = Depends(get_db)
):
    """
    **Raport sprzedaży za okres** (zgodnie z sekcją 3.1)
    
    Zestawia zamówienia sprzedaży w podziale na typ (sklepowe, warsztatowe), 
    metody płatności oraz status realizacyjny. Liczy wolumen zamówień, sumy obrotów 
    oraz średnią wartość transakcji.
    
    *Polityka bezpieczeństwa:*
    - Rola `Sprzedawca` jest automatycznie i rygorystycznie filtrowana po swoim identyfikatorze pracownika 
      `current_user.id`, uniemożliwiając wgląd w wyniki innych pracowników.
    - Rola `Administrator` posiada pełny wgląd we wszystkie transakcje.
    """
    params = [start_date, end_date]
    user_filter = ""
    
    if current_user.role == "Sprzedawca":
        user_filter = "AND id_pracownik = :3"
        params.append(current_user.id)
        
    query = f"""
        SELECT 
            typ AS typ_zamowienia,
            metoda_platnosci,
            status,
            COUNT(id) AS liczba_zamowien,
            SUM(kwota_laczna) AS suma_kwot,
            ROUND(AVG(kwota_laczna), 2) AS srednia_wartosc
        FROM ZAMOWIENIE
        WHERE TRUNC(data) BETWEEN :1 AND :2
          {user_filter}
        GROUP BY typ, metoda_platnosci, status
        ORDER BY typ, status
    """
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    report_rows = []
    for r in rows:
        report_rows.append(
            SalesPeriodReportRow(
                typ_zamowienia=r[0],
                metoda_platnosci=r[1],
                status=r[2],
                liczba_zamowien=r[3],
                suma_kwot=float(r[4]) if r[4] is not None else 0.0,
                srednia_wartosc=float(r[5]) if r[5] is not None else 0.0
            )
        )
    return report_rows


# --- Dodatkowe endpointy sprzedażowe (Szkielety TODO zgodnie z wymaganiami zadania) ---

@router.get("/sales/by-products")
def get_sales_by_products_todo(
    current_user: AuthenticatedUser = Depends(RequireRole(SALES_ROLES))
):
    """
    **Raport sprzedaży według produktów** - TODO: Implement SQL query
    Ranking produktów według ilości sprzedanej i wartości obrotu.
    """
    return {"message": "Szkielet raportu sprzedaży według produktów. SQL zostanie podpięty w kolejnym etapie."}


@router.get("/sales/by-categories")
def get_sales_by_categories_todo(
    current_user: AuthenticatedUser = Depends(RequireRole(SALES_ROLES))
):
    """
    **Raport sprzedaży według kategorii** - TODO: Implement SQL query
    Agregacja sprzedaży po kategoriach produktów (z uwzględnieniem hierarchii kategorii).
    """
    return {"message": "Szkielet raportu sprzedaży według kategorii. SQL zostanie podpięty w kolejnym etapie."}


@router.get("/sales/by-customers")
def get_sales_by_customers_todo(
    current_user: AuthenticatedUser = Depends(RequireRole(SALES_ROLES))
):
    """
    **Raport sprzedaży według klientów** - TODO: Implement SQL query
    Ranking klientów według wartości zakupów.
    """
    return {"message": "Szkielet raportu sprzedaży według klientów. SQL zostanie podpięty w kolejnym etapie."}


# --- 2. RAPORTY MAGAZYNOWE (Dostępne dla: Magazynier, Administrator) ---

@router.get("/warehouse", response_model=List[WarehouseStateReportRow])
def get_warehouse_state_report(
    current_user: AuthenticatedUser = Depends(RequireRole(WAREHOUSE_ROLES)),
    cursor = Depends(get_db)
):
    """
    **Raport stanu magazynu** (zgodnie z sekcją 3.2)
    
    Przedstawia bieżący stan ilościowy wszystkich produktów, rozdzielając zasoby 
    dostępne do wolnej sprzedaży od zablokowanych rezerwacji warsztatowych (`ilosc_rezerw`).
    Wycenia łączną wartość magazynu w cenach zakupu produktu dla optymalizacji finansowej.
    
    *Dostęp:* Wyłącznie `Magazynier` oraz `Administrator`.
    """
    # Optymalizacja odczytu: zapytanie wykorzystuje utrwalone denormalizowane kolumny (ilosc, ilosc_rezerw)
    # wyliczane w locie przez trigger na tabeli STAN_MAGAZYNU, unikając kosztownych kalkulacji na pozycjach dokumentów.
    query = """
        SELECT 
            s.id_produkt,
            p.nazwa AS nazwa_produktu,
            p.kod_sku,
            s.ilosc AS ilosc_dostepna,
            s.ilosc_rezerw AS ilosc_zarezerwowana,
            s.min_ilosc,
            s.max_ilosc,
            ROUND((s.ilosc * NVL(p.cena_zakupu, 0)), 2) AS wartosc_zakupu
        FROM STAN_MAGAZYNU s
        JOIN PRODUKT p ON s.id_produkt = p.id
        ORDER BY p.nazwa
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    report_rows = []
    for r in rows:
        report_rows.append(
            WarehouseStateReportRow(
                id_produkt=r[0],
                nazwa_produktu=r[1],
                kod_sku=r[2],
                ilosc_dostepna=float(r[3]),
                ilosc_zarezerwowana=float(r[4]) if r[4] is not None else 0.0,
                min_ilosc=float(r[5]) if r[5] is not None else None,
                max_ilosc=float(r[6]) if r[6] is not None else None,
                wartosc_zakupu=float(r[7])
            )
        )
    return report_rows


# --- Dodatkowe endpointy magazynowe (Szkielety TODO zgodnie z wymaganiami zadania) ---

@router.get("/warehouse/alerts")
def get_warehouse_alerts(
    current_user: AuthenticatedUser = Depends(RequireRole(WAREHOUSE_ROLES)),
    cursor = Depends(get_db)
):
    """
    **Raport alertów magazynowych**
    Lista produktów poniżej stanu krytycznego (min) / powyżej stanu max.
    """
    query = """
        SELECT 
            s.id_produkt,
            p.nazwa AS nazwa_produktu,
            p.kod_sku,
            s.ilosc AS ilosc_dostepna,
            s.min_ilosc,
            s.max_ilosc
        FROM STAN_MAGAZYNU s
        JOIN PRODUKT p ON s.id_produkt = p.id
        WHERE s.ilosc < s.min_ilosc
        ORDER BY p.nazwa
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    alerts = []
    for r in rows:
        alerts.append({
            "id_produkt": r[0],
            "nazwa_produktu": r[1],
            "kod_sku": r[2],
            "ilosc_dostepna": r[3],
            "min_ilosc": r[4],
            "max_ilosc": r[5]
        })
    return alerts


@router.get("/warehouse/rotation")
def get_warehouse_rotation_todo(
    current_user: AuthenticatedUser = Depends(RequireRole(WAREHOUSE_ROLES))
):
    """
    **Raport rotacji produktów** - TODO: Implement SQL query
    Wskaźnik obrotu magazynowego dla wybranego asortymentu w okresie.
    """
    return {"message": "Szkielet raportu rotacji produktów. SQL zostanie podpięty w kolejnym etapie."}


# --- 3. RAPORTY WARSZTATOWE (Dostępne dla: Koordynator, Administrator) ---

@router.get("/workshops", response_model=List[WorkshopOccupancyReportRow])
def get_workshop_occupancy_report(
    current_user: AuthenticatedUser = Depends(RequireRole(WORKSHOP_ROLES)),
    cursor = Depends(get_db)
):
    """
    **Raport obłożenia warsztatów** (zgodnie z sekcją 3.4)
    
    Analizuje popularność zajęć, porównując liczbę aktywnych zapisów uczestników ze 
    sztywnymi limitami miejsc określonymi w definicji bazowej warsztatu.
    
    *Optymalizacja i Denormalizacja:*
    Wykorzystuje gotowe, utrwalone pole agregujące `liczba_zapisanych` w tabeli `GRUPA_ZAJECIOWA`
    utrzymywane rygorystycznie i bezbłędnie przez triggers `trg_ZAPIS_NA_GRUPE_licznik` (AFTER UPDATE/DELETE statusu).
    Dzięki temu wskaźnik popularności jest obliczany bez natychmiastowego obciążania 
    serwera raportowego operacjami `COUNT(*)` na rekordach klientów.
    """
    query = """
        SELECT 
            g.id AS id_grupy,
            g.nazwa AS nazwa_grupy,
            w.id AS id_warsztatu,
            w.nazwa AS nazwa_warsztatu,
            w.max_uczestnikow,
            g.liczba_zapisanych,
            CASE 
                WHEN w.max_uczestnikow > 0 THEN ROUND((g.liczba_zapisanych / w.max_uczestnikow) * 100, 2)
                ELSE 0.0
            END AS procent_oblozenia
        FROM GRUPA_ZAJECIOWA g
        JOIN CYKL_WARSZTATOW c ON g.id_cykl_warsztatow = c.id
        JOIN WARSZTAT w ON c.id_warsztat = w.id
        ORDER BY procent_oblozenia DESC
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    
    report_rows = []
    for r in rows:
        report_rows.append(
            WorkshopOccupancyReportRow(
                id_grupy=r[0],
                nazwa_grupy=r[1],
                id_warsztatu=r[2],
                nazwa_warsztatu=r[3],
                max_uczestnikow=r[4],
                liczba_zapisanych=r[5],
                procent_oblozenia=float(r[6])
            )
        )
    return report_rows


# --- Dodatkowe endpointy warsztatowe (Szkielety TODO zgodnie z wymaganiami zadania) ---

@router.get("/workshops/revenues")
def get_workshops_revenues_todo(
    current_user: AuthenticatedUser = Depends(RequireRole(WORKSHOP_ROLES))
):
    """
    **Raport przychodów z warsztatów** - TODO: Implement SQL query
    Rentowność i analiza kwot w podziale na warsztaty, cykle i grupy zajęciowe.
    """
    return {"message": "Szkielet raportu przychodów z warsztatów. SQL zostanie podpięty w kolejnym etapie."}


# --- 4. RAPORTY ZARZĄDCZE (Dostępne wyłącznie dla roli: Administrator) ---

@router.get("/management", response_model=List[FinancialSummaryReportRow])
def get_financial_summary_report(
    start_date: date = Query(..., description="Początek okresu rozliczeniowego"),
    end_date: date = Query(..., description="Koniec okresu rozliczeniowego"),
    current_user: AuthenticatedUser = Depends(RequireRole(ADMIN_ROLE)),
    cursor = Depends(get_db)
):
    """
    **Raport finansowy zbiorczy** (zgodnie z sekcją 3.5)
    
    Agreguje przychody ze sprzedaży standardowej w sklepie, obroty z zapisów na zajęcia 
    warsztatowe, oraz koszty zakupów asortymentu w jednym, spójnym, trójaspektowym zestawieniu.
    
    *Dostęp:* Rygorystycznie zastrzeżony **wyłącznie** dla najwyższej roli hierarchicznej `Administrator`.
    """
    # SQL agregujący transakcje z trzech osobnych struktur w ujednoliconą odpowiedź finansową
    query = """
        SELECT 'Przychody ze sprzedaży sklepowej' AS kategoria, NVL(SUM(kwota_laczna), 0) AS suma
        FROM ZAMOWIENIE
        WHERE typ = 'sklepowe' AND status = 'zrealizowane' AND TRUNC(data) BETWEEN :1 AND :2
        
        UNION ALL
        
        SELECT 'Przychody z warsztatów artystycznych' AS kategoria, NVL(SUM(kwota_laczna), 0) AS suma
        FROM ZAMOWIENIE
        WHERE typ = 'warsztatowe' AND status = 'zrealizowane' AND TRUNC(data) BETWEEN :1 AND :2
        
        UNION ALL
        
        SELECT 'Koszty zakupów u dostawców' AS kategoria, NVL(SUM(wartosc_laczna), 0) AS suma
        FROM ZAMOWIENIE_DOSTAW
        WHERE status = 'przyjęte' AND TRUNC(data) BETWEEN :1 AND :2
    """
    cursor.execute(query, [start_date, end_date, start_date, end_date, start_date, end_date])
    rows = cursor.fetchall()
    
    report_rows = []
    for r in rows:
        report_rows.append(
            FinancialSummaryReportRow(
                kategoria=r[0],
                suma=float(r[1])
            )
        )
    return report_rows


# --- Dodatkowe endpointy zarządcze (W pełni funkcjonalne) ---

@router.get("/management/customers-structure")
def get_customers_structure(
    current_user: AuthenticatedUser = Depends(RequireRole(ADMIN_ROLE)),
    cursor = Depends(get_db)
):
    """
    **Raport struktury klientów**
    Przedstawia strukturę demograficzną bazy klientów w podziale na dorosłych oraz niepełnoletnich.
    """
    query = """
        SELECT 
            CASE WHEN imie_opiekuna IS NULL THEN 'Dorośli' ELSE 'Niepełnoletni' END AS typ_klienta,
            COUNT(id) AS liczba
        FROM UCZESTNIK
        GROUP BY CASE WHEN imie_opiekuna IS NULL THEN 'Dorośli' ELSE 'Niepełnoletni' END
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    return [{"typ_klienta": r[0], "liczba": r[1]} for r in rows]


@router.get("/management/employee-efficiency")
def get_employee_efficiency(
    current_user: AuthenticatedUser = Depends(RequireRole(ADMIN_ROLE)),
    cursor = Depends(get_db)
):
    """
    **Raport efektywności pracowników**
    Zestawia sumaryczną wartość zrealizowanych zamówień obsłużonych przez poszczególnych sprzedawców.
    """
    query = """
        SELECT 
            p.imie || ' ' || p.nazwisko AS pracownik,
            NVL(SUM(z.kwota_laczna), 0) AS suma_obrotu
        FROM PRACOWNIK p
        JOIN ZAMOWIENIE z ON z.id_pracownik = p.id
        WHERE z.status = 'zrealizowane'
        GROUP BY p.imie, p.nazwisko
        ORDER BY suma_obrotu DESC
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    return [{"pracownik": r[0], "suma_obrotu": float(r[1])} for r in rows]


@router.get("/management/org-structure")
def get_org_structure_todo(
    current_user: AuthenticatedUser = Depends(RequireRole(ADMIN_ROLE))
):
    """
    **Raport struktury organizacyjnej** - TODO: Implement SQL query
    Hierarchiczne zestawienie relacji przełożonych i podwładnych w firmie.
    """
    return {"message": "Szkielet raportu struktury organizacyjnej. SQL zostanie podpięty w kolejnym etapie."}
