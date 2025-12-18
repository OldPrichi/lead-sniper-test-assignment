import json
from pathlib import Path

INPUT_PATH = Path("data/companies_with_site_features.json")
OUTPUT_PATH = Path("data/companies_normalized.json")

def normalize_company(company: dict) -> dict:

    normalized = {
        "inn": company.get("inn", ""),
        "name": company.get("name", ""),
        "site": (company.get("sites") or [company.get("site", "")])[0],
        "support_team_size_min": company.get("support_team_size_min"),
        "support_evidence": company.get("support_evidence", ""),
        "evidence_url": company.get("evidence_url", ""),
        "evidence_type": company.get("evidence_type", ""),
        "source": company.get("source", ""),
    }

    feature_keys = [
        "has_support_email", "has_contact_form", "has_online_chat",
        "has_messengers", "has_support_section", "has_kb_or_faq", "mentions_24_7",
    ]
    for key in feature_keys:
        normalized[key] = int(bool(company.get(key)))
        
    normalized["revenue"] = company.get("revenue", "")
    normalized["okved_main"] = company.get("okved_main", "")

    return normalized

def main():
    with open(INPUT_PATH, encoding="utf-8") as f:
        companies = json.load(f)

    normalized_companies = []
    for company in companies:
        if company.get("support_team_size_min", 0) >= 10 and company.get("support_evidence"):
            normalized_companies.append(normalize_company(company))
            
    print(f"После фильтрации и нормализации осталось {len(normalized_companies)} компаний.")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(normalized_companies, f, ensure_ascii=False, indent=2)

    print("merge_normalize завершён")
    print(f"Файл сохранён: {OUTPUT_PATH.resolve()}")


if __name__ == "__main__":
    main()