import json
import re
from pathlib import Path
from collections import defaultdict

RAW_DIR = Path("data/raw/hh")

ROLE_KEYWORDS = {
    "l1": ["первая линия", "l1", "1 линия"],
    "l2": ["вторая линия", "l2", "2 линия"],
    "chat": ["чат"],
    "phone": ["телефон", "звон"],
    "email": ["почт"],
    "qa": ["qa", "контроль качества"],
    "moderation": ["модерац"]
}

KEYWORDS_24_7 = [
    "24/7",
    "круглосуточ",
    "always on",
    "без выходных"
]

KEYWORDS_SHIFTS = [
    "2/2",
    "смен",
    "ночн",
    "график"
]

def load_all_vacancies():
    vacancies = {}

    for file in RAW_DIR.glob("*.json"):
        with open(file, encoding="utf-8") as f:
            data = json.load(f)
            for v in data.get("items", []):
                vacancies[v['id']] = v

    print(f"Загружено {len(vacancies)} уникальных вакансий.")
    return list(vacancies.values())

def group_by_employer(vacancies):
    companies = defaultdict(list)

    for v in vacancies:
        employer = v.get("employer")
        if not employer:
            continue

        employer_id = employer.get("id")
        if employer_id:
            companies[employer_id].append(v)

    return companies

def extract_roles(text: str) -> set:
    roles = set()
    for role, keywords in ROLE_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                roles.add(role)
    return roles

def mentions_any(text, keywords):
    return any(kw in text for kw in keywords)

A_LEVEL_PATTERN = re.compile(
    r"(поддержк|контакт-центр|call center|support).{0,60}(более|около|~)?\s*(\d{2,4})\s*(чел|сотрудник|оператор|специалист)",
    re.IGNORECASE
)

def find_direct_size(text):
    match = A_LEVEL_PATTERN.search(text)
    if match:
        return int(match.group(2))
    return None

def process_company(vacancies):
    roles = set()
    mentions_24_7 = False
    mentions_shifts = False
    max_direct_size = 0  

    for v in vacancies:
        raw_text = f"{v.get('name', '')} {v.get('description', '')}"
        text = strip_html_tags(raw_text).lower()

        roles.update(extract_roles(text))

        if not mentions_24_7 and mentions_any(text, KEYWORDS_24_7):
            mentions_24_7 = True

        if not mentions_shifts and mentions_any(text, KEYWORDS_SHIFTS):
            mentions_shifts = True

        current_size = find_direct_size(text)
        if current_size:
            max_direct_size = max(max_direct_size, current_size)

    open_support_vacancies = len(vacancies)

    # --- Уровень А: Прямое доказательство ---
    if max_direct_size >= 10:
        return {
            "support_team_size_min": max_direct_size,
            "evidence_type": "jobs",
            "support_evidence": f"Уровень А: Прямое упоминание размера команды: {max_direct_size} человек.",
        }

    # --- Уровень B: Косвенная оценка ---
    size_min = 0
    size_min += open_support_vacancies * 2
    size_min += len(roles)
    
    if mentions_24_7:
        size_min += 3
    elif mentions_shifts:
        size_min += 2

    evidence_parts = []
    if open_support_vacancies > 0:
        evidence_parts.append(f"{open_support_vacancies} вакансий")
    if len(roles) > 0:
        evidence_parts.append(f"{len(roles)} ролей ({', '.join(sorted(list(roles)))})")
    if mentions_24_7:
        evidence_parts.append("24/7")
    if mentions_shifts and not mentions_24_7:
        evidence_parts.append("сменный график")
        
    support_evidence_str = "Уровень B: Оценка на основе: " + "; ".join(evidence_parts)

    return {
        "support_team_size_min": size_min,
        "evidence_type": "jobs",
        "support_evidence": support_evidence_str,
    }
def strip_html_tags(text: str) -> str:
    return re.sub('<[^<]+?>', ' ', text)

def main():
    print("Шаг 1: Загрузка и дедупликация вакансий...")
    all_vacancies = load_all_vacancies()

    print("Шаг 2: Группировка вакансий по компаниям...")
    companies_vacancies = group_by_employer(all_vacancies)

    print(f"Шаг 3: Анализ {len(companies_vacancies)} компаний...")
    results = []
    for _, vacancies in companies_vacancies.items():
        analysis = process_company(vacancies)
        
        if analysis["support_team_size_min"] < 10:
            continue

        first_vacancy = vacancies[0]
        employer_info = first_vacancy.get("employer", {})
        company_data = {
            "inn": employer_info.get("inn"),
            "name": employer_info.get("name"),
            "site": employer_info.get("site_url"),
            "evidence_url": first_vacancy.get("alternate_url"),
            "source": "hh_api"
        }
        company_data.update(analysis)
        results.append(company_data)
    
    print(f"Найдено {len(results)} компаний с поддержкой 10+.")

    output_path = Path("data/companies_from_jobs.json")
    output_path.parent.mkdir(exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Результат сохранен в {output_path}")

if __name__ == "__main__":
    main()