import json
import re
import time
import requests
from pathlib import Path
from bs4 import BeautifulSoup
from collections import defaultdict
from urllib.parse import urljoin, urlparse

INPUT_PATH = Path("data/companies_resolved.json")
OUTPUT_PATH = Path("data/companies_with_site_features.json")
CACHE_DIR = Path("data/cache/sites")

REQUEST_DELAY = 1.0
TIMEOUT = 15

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}

SUPPORT_PATHS = [
    "/", "/support", "/help", "/contacts", "/contact",
    "/faq", "/knowledge", "/support-center"
]

CHAT_KEYWORDS = [
    "jivo", "livetex", "intercom", "zendesk", "livechat"
]

MESSENGER_KEYWORDS = [
    "t.me/", "telegram", "wa.me", "whatsapp", "viber"
]

KB_FAQ_KEYWORDS = [
    "faq", "чзв", "часто задаваемые вопросы", "база знаний", "knowledge base"
]

EMAIL_RE = re.compile(
    r"(support|help|info|service|client)[\w.-]*@[\w.-]+\.\w+",
    re.I
)

TEXT_24_7 = re.compile(
    r"24\s*/\s*7|круглосуточ|без\s+выходн",
    re.I
)

def fetch_page(url: str) -> str | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        return r.text
    except Exception:
        return None

def analyze_html(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True).lower()
    html_lower = html.lower()

    return {
        "has_support_email": bool(EMAIL_RE.search(html)),
        "has_contact_form": bool(soup.find("form")),
        "has_online_chat": any(k in html_lower for k in CHAT_KEYWORDS),
        "has_messengers": any(k in html_lower for k in MESSENGER_KEYWORDS),
        "mentions_24_7": bool(TEXT_24_7.search(text)),
        "has_kb_or_faq": any(k in text for k in KB_FAQ_KEYWORDS),
    }

def enrich_company(company: dict) -> dict:
    sites = company.get("sites", [])
    features = {
        "has_support_email": False,
        "has_contact_form": False,
        "has_online_chat": False,
        "has_messengers": False,
        "has_support_section": False,

        "has_kb_or_faq": False,
        "mentions_24_7": False,
    }

    if not sites:
        return {**company, **features}

    for site in sites:
        parsed = urlparse(site)
        if not parsed.scheme or not parsed.netloc:
            continue

        base_url = f"{parsed.scheme}://{parsed.netloc}"

        for path in SUPPORT_PATHS:
            url = urljoin(base_url, path)

            cache_name = re.sub(r"[^\w]", "_", url)[:100]
            cache_file = CACHE_DIR / f"{cache_name}.html"

            if cache_file.exists():
                html = cache_file.read_text(encoding="utf-8")
            else:
                html = fetch_page(url)
                if not html:
                    continue
                cache_file.write_text(html, encoding="utf-8")
                time.sleep(REQUEST_DELAY)

            page_features = analyze_html(html)

            for key, value in page_features.items():
                features[key] = features[key] or value

            if path != "/":
                features["has_support_section"] = True
    
    return {**company, **features}


def main():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    with open(INPUT_PATH, encoding="utf-8") as f:
        companies = json.load(f)

    enriched = []
    for i, company in enumerate(companies):
        print(f"[{i+1}/{len(companies)}] {company.get('name')}")
        enriched.append(enrich_company(company))

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)

    print("enrich_sites завершён")

if __name__ == "__main__":
    main()