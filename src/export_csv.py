import json
import csv
from pathlib import Path

INPUT_PATH = Path("data/companies_normalized.json")
OUTPUT_PATH = Path("data/companies_final.csv")


def main():
    with open(INPUT_PATH, encoding="utf-8") as f:
        companies = json.load(f)

    if not companies:
        print("Нет данных для экспорта")
        return

    # Заголовки CSV = ключи первого объекта
    fieldnames = list(companies[0].keys())

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(companies)

    print("export_csv завершён")
    print(f"CSV сохранён: {OUTPUT_PATH.resolve()}")
    print(f"Экспортировано строк: {len(companies)}")


if __name__ == "__main__":
    main()