import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).parent / "src"

PIPELINE_STEPS = [
    "collect_seeds.py",
    "enrich_jobs.py",
    "resolve_companies.py",
    "enrich_sites.py",
    "merge_normalize.py",
    "export_csv.py",
]

STEP_DESCRIPTIONS = {
    "collect_seeds.py": "Сбор сидов (вакансий) с HH.ru API",
    "enrich_jobs.py": "Анализ вакансий и расчет размера поддержки",
    "resolve_companies.py": "Сопоставление юрлиц и обогащение (Rusprofile)",
    "enrich_sites.py": "Анализ сайтов и сбор фичей поддержки",
    "merge_normalize.py": "Финальная нормализация данных",
    "export_csv.py": "Экспорт в итоговый companies.csv",
}

def run_pipeline():
    """
    Запускает все шаги ETL-пайплайна последовательно как отдельные процессы.
    """
    print("=" * 60)
    print("Запуск полного ETL-пайплайна...")
    print("=" * 60)

    for i, step_script in enumerate(PIPELINE_STEPS):
        description = STEP_DESCRIPTIONS.get(step_script, "Неизвестный шаг")
        script_path = SRC_DIR / step_script
        
        print(f"\n--- Шаг {i+1}/{len(PIPELINE_STEPS)}: {description} ---")
        print(f"▶ Выполняется скрипт: {script_path.relative_to(Path.cwd())}")

        if not script_path.exists():
            print(f"ОШИБКА: Скрипт не найден: {script_path}")
            break

        result = subprocess.run(
            [sys.executable, str(script_path)],
            encoding='utf-8',
        )

        if result.returncode != 0:
            print(f"\nОШИБКА: Скрипт {step_script} завершился с кодом {result.returncode}.")
            print("Выполнение пайплайна прервано.")
            break
        else:
            print(f"Шаг '{step_script}' успешно завершен.")

    else:
        print("\n" + "=" * 60)
        print("Пайплайн успешно завершен! Итоговый файл находится в data/companies.csv")
        print("=" * 60)


if __name__ == "__main__":
    run_pipeline()