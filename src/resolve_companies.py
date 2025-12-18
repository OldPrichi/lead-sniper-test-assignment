import json
import re
import time
import requests
from pathlib import Path
from bs4 import BeautifulSoup
from collections import defaultdict

# --- КОНФИГУРАЦИЯ ---
INPUT_PATH = Path("data/companies_from_jobs.json")
OUTPUT_PATH = Path("data/companies_resolved.json")
CACHE_DIR = Path("data/cache/rusprofile_resolved")
BASE_SEARCH_URL = "https://www.rusprofile.ru/search"
REQUEST_DELAY = 1.5

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}

def normalize_name(name: str) -> str:
    if not name: return ""
    name = name.lower()
    stop_words = [
        'ооо', 'ао', 'пао', 'зао', 'гк', 'банк', 'группа компаний',
        'тд', 'торговый дом', 'имени', 'технологии'
    ]
    for word in stop_words:
        name = name.replace(word, ' ')
    
    name = re.sub(r'[\"«»(),.]', ' ', name)
    name = re.sub(r'\s+', ' ', name)
    return name.strip()

def search_rusprofile(query: str, session: requests.Session) -> list:
    params = {"query": query}
    try:
        response = session.get(BASE_SEARCH_URL, params=params, timeout=20)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"  -> Сетевая ошибка при запросе к Rusprofile: {e}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    results = []

    for item in soup.select(".list-element"):
        title = item.select_one(".list-element__title")
        if not title:
            continue

        status_element = item.select_one(".list-element__text.warning, .list-element__status")
        is_liquidated = bool(status_element and "ликвид" in status_element.text.lower())

        name = title.text.strip()
        url = "https://www.rusprofile.ru" + title["href"]
        
        inn = None
        row_info = item.select_one(".list-element__row-info")
        if row_info:
            inn_span = row_info.find("span", string=re.compile(r"ИНН"))
            if inn_span:
                inn = inn_span.text.replace("ИНН:", "").strip()

        results.append({
            "name": name,
            "url": url,
            "inn": inn,
            "is_liquidated": is_liquidated,
            "is_active": not is_liquidated,
        })
    return results

def parse_company_page(url: str, session: requests.Session) -> dict:
    response = session.get(url, timeout=20)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    sites = []
    for a in soup.select('a[itemprop="url"]'):
        href = a.get("href")
        if href and href.startswith("http"):
            sites.append(href.strip())

    text = soup.get_text(" ", strip=True)
    inn_match = re.search(r"ИНН\s*:?[\s]*(\d{10}|\d{12})", text)
    ogrnip_match = re.search(r"ОГРНИП\s*:?[\s]*(\d{15})", text)

    inn = None
    if inn_match:
        inn = inn_match.group(1)
    elif ogrnip_match:
        inn = f"ОГРНИП: {ogrnip_match.group(1)}"

    return {
        "inn": inn,
        "sites": list(dict.fromkeys(sites))  # дедуп
    }

def score_candidate(candidate: dict, query: str, original_inn: str = None) -> int:
    score = 0
    candidate_name = normalize_name(candidate.get("name", ""))
    
    if original_inn and candidate.get("inn") == original_inn: score += 20
    if candidate_name == query: score += 5
    if query in candidate_name: score += 3
    if candidate_name in query: score += 3
    if candidate.get("is_active"): score += 4
    if candidate.get("is_liquidated"): score -= 10
    if candidate.get("inn"): score += 2
        
    return score

def resolve_company(company: dict, session: requests.Session) -> dict:
    original_name = company.get("name", "")
    original_inn = company.get("inn")
    query = normalize_name(original_name)

    search_results = search_rusprofile(query, session)
    time.sleep(REQUEST_DELAY)

    if not search_results:
        return {**company, "resolve_status": "not_found", "resolve_source": "rusprofile"}

    scored_candidates = sorted(
        [(score_candidate(c, query, original_inn), c) for c in search_results],
        key=lambda x: x[0],
        reverse=True
    )

    best_score, best_candidate = scored_candidates[0]
    print(f"  -> Лучший кандидат: '{best_candidate['name']}' с оценкой {best_score}")

    if best_score < 4:
        print(f"  -> Оценка слишком низкая. Результат неоднозначен.")
        return {**company, "resolve_status": "ambiguous", "resolve_source": "rusprofile"}

    try:
        details = parse_company_page(best_candidate['url'], session)
        time.sleep(REQUEST_DELAY)
    except Exception as e:
        return {**company, "resolve_status": "page_parse_error", "resolve_source": "rusprofile", "error": str(e)}

    resolved_data = {**company, **details}
    
    if not resolved_data.get("site") and company.get("site"):
        resolved_data["site"] = company["site"]

    resolved_data["resolve_status"] = "resolved_by_scoring"
    resolved_data["resolve_source"] = "rusprofile"
    resolved_data["resolve_score"] = best_score
    return resolved_data

def main():
    with open(INPUT_PATH, encoding="utf-8") as f:
        companies = json.load(f)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Результаты будут кэшироваться в: {CACHE_DIR.resolve()}")
    
    session = requests.Session()
    session.headers.update(HEADERS)
    
    resolved_companies = []
    stats = defaultdict(int)

    for i, company in enumerate(companies):
        print(f"\n[{i+1}/{len(companies)}] Обработка: '{company.get('name', 'N/A')}'")
        
        cache_key = normalize_name(company.get('name', ''))
        safe_cache_key = re.sub(r'[\\/*?:"<>|]', "", cache_key)[:100]
        if not safe_cache_key: continue
        cache_file = CACHE_DIR / f"{safe_cache_key}.json"

        if cache_file.exists():
            print(f"  -> Найден кэш. Загрузка из файла {cache_file.name}")
            with open(cache_file, 'r', encoding='utf-8') as f: result = json.load(f)
        else:
            print("  -> Кэш не найден. Выполняется resolve...")
            result = resolve_company(company, session)
            with open(cache_file, 'w', encoding='utf-8') as f: json.dump(result, f, ensure_ascii=False, indent=2)

        stats[result.get("resolve_status", "error")] += 1
        resolved_companies.append(result)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(resolved_companies, f, ensure_ascii=False, indent=2)

    print("\n" + "="*30 + "\nОбработка завершена.")
    print("Статистика разрешения:")
    for status, count in stats.items(): print(f"- {status.capitalize()}: {count}")
    print(f"Итоговый файл сохранен в: {OUTPUT_PATH.resolve()}")

if __name__ == "__main__":
    main()