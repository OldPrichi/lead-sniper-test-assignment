import requests
import time
import json
from pathlib import Path
import logging

BASE_URL = "https://api.hh.ru/vacancies"
AREA_RUSSIA = 113
PER_PAGE = 100
MAX_PAGES = 20
SLEEP_SECONDS = 0.5
HEADERS = {
    "User-Agent": "MyTestTask (contact: oldprichiw@yandex.ru)"
}

SEARCH_QUERIES = [
    "customer support",
    "служба поддержки",
    "техническая поддержка",
    "helpdesk",
    "контакт-центр",
    "call center",
    "клиентский сервис",
    "специалист поддержки",
    "оператор колл-центра"
]

RAW_DIR = Path("data/raw/hh")
RAW_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def fetch_page(query: str, page: int) -> dict:
    params = {
        "text": query,
        "area": AREA_RUSSIA,
        "per_page": PER_PAGE,
        "page": page,
        "order_by": "publication_time"
    }

    response = requests.get(BASE_URL, params=params, headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response.json()

def save_raw_json(query: str, page: int, data: dict):
    safe_query = query.replace(" ", "_")
    file_path = RAW_DIR / f"{safe_query}_page_{page}.json"

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def collect_for_query(query: str):
    for page in range(MAX_PAGES):
        logging.info(f"Query='{query}' Page={page}")

        try:
            data = fetch_page(query, page)
            save_raw_json(query, page, data)

            if page >= data.get("pages", 0) - 1:
                break

            time.sleep(SLEEP_SECONDS)

        except Exception as e:
            logging.error(f"{query} page {page}: {e}", exc_info=True)
            break

def main():
    for query in SEARCH_QUERIES:
        collect_for_query(query)

if __name__ == "__main__":
    main()