import os
import requests
import streamlit as st
from typing import Dict, Any, Optional, List

# Retrieve API Base URL, default to standard development port
API_BASE_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000/api")


class APIClient:
    """
    Standardized API Client using requests to communicate with the FastAPI backend.
    Automatically handles JWT header injections from Streamlit's session state.
    """

    @staticmethod
    def _get_headers() -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if "access_token" in st.session_state and st.session_state["access_token"]:
            headers["Authorization"] = f"Bearer {st.session_state['access_token']}"
        return headers

    @classmethod
    def request(
        cls, method: str, path: str, json: Optional[Dict[str, Any]] = None, params: Optional[Dict[str, Any]] = None
    ) -> requests.Response:
        """
        Sends an HTTP request with proper authorization headers.
        """
        url = f"{API_BASE_URL}/{path.lstrip('/')}"
        headers = cls._get_headers()
        try:
            response = requests.request(method, url, json=json, params=params, headers=headers)
            return response
        except requests.exceptions.RequestException as e:
            st.error(f"Błąd połączenia z serwerem API: {e}")
            raise e

    @classmethod
    def login(cls, email: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticates the user by sending their professional email to the login endpoint.
        """
        url = f"{API_BASE_URL}/auth/login"
        payload = {"username": email, "password": password}
        try:
            response = requests.post(url, json=payload)
            if response.status_code == 200:
                data = response.json()
                st.session_state["access_token"] = data["access_token"]
                return data
            else:
                try:
                    error_detail = response.json().get("detail", "Błąd uwierzytelnienia")
                except ValueError:
                    error_detail = response.text
                st.error(f"Logowanie nieudane: {error_detail}")
                return None
        except Exception as e:
            st.error(f"Nie udało się połączyć z API: {e}")
            return None

    @classmethod
    def get_me(cls) -> Optional[Dict[str, Any]]:
        """
        Fetches currently authenticated user's profile details & assigned system role.
        """
        response = cls.request("GET", "/auth/me")
        if response.status_code == 200:
            return response.json()
        return None

    # --- 1. WORKSHOPS MODULE ---

    @classmethod
    def get_workshops(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/workshops")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def create_workshop(cls, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        response = cls.request("POST", "/workshops", json=data)
        if response.status_code == 201:
            return response.json()
        st.error(f"Nie udało się utworzyć warsztatu: {response.text}")
        return None

    @classmethod
    def get_cycles(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/workshops/cycles")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_editions(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/workshops/editions")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def reserve_materials(cls, edition_id: int) -> Dict[str, Any]:
        response = cls.request("POST", f"/workshops/editions/{edition_id}/reserve_materials")
        return {"status": response.status_code, "data": response.json() if response.status_code == 200 else response.text}

    @classmethod
    def finish_edition(cls, edition_id: int) -> Dict[str, Any]:
        response = cls.request("POST", f"/workshops/editions/{edition_id}/finish")
        return {"status": response.status_code, "data": response.json() if response.status_code == 200 else response.text}

    @classmethod
    def get_groups(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/workshops/groups")
        return response.json() if response.status_code == 200 else []

    # --- 2. WAREHOUSE MODULE ---

    @classmethod
    def get_stock(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/warehouse/stock")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def correct_stock(cls, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        response = cls.request("POST", "/warehouse/correct", json=data)
        if response.status_code == 200:
            return response.json()
        st.error(f"Błąd korekty stanu: {response.text}")
        return None

    # --- 3. ASSORTMENT MODULE ---

    @classmethod
    def get_categories(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/assortment/categories")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def create_category(cls, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        response = cls.request("POST", "/assortment/categories", json=data)
        return response.json() if response.status_code == 201 else None

    @classmethod
    def get_products(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/assortment/products")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def create_product(cls, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        response = cls.request("POST", "/assortment/products", json=data)
        return response.json() if response.status_code == 201 else None

    # --- 4. HR AND INSTRUCTORS MODULE ---

    @classmethod
    def get_employees(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/hr/employees")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_instructors(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/hr/instructors")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def update_instructor(cls, instructor_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        response = cls.request("PUT", f"/hr/instructors/{instructor_id}", json=data)
        return response.json() if response.status_code == 200 else None

    # --- 5. ANALYTICS & REPORTS MODULE ---

    @classmethod
    def get_sales_report(cls, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/sales", params={"start_date": start_date, "end_date": end_date})
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_warehouse_report(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/warehouse")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_workshop_occupancy_report(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/workshops")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_financial_summary_report(cls, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/management", params={"start_date": start_date, "end_date": end_date})
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_warehouse_alerts(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/warehouse/alerts")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_customers_structure(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/management/customers-structure")
        return response.json() if response.status_code == 200 else []

    @classmethod
    def get_employee_efficiency(cls) -> List[Dict[str, Any]]:
        response = cls.request("GET", "/reports/management/employee-efficiency")
        return response.json() if response.status_code == 200 else []
