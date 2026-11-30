import json
import os
import datetime
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

BASE_URL = "https://www.tsa.gov/travel/passenger-volumes"
CURRENT_YEAR = str(datetime.datetime.now().year)

os.makedirs("raw_data", exist_ok=True)

def get_year_links(page):
    print(f"Opening TSA main page: {BASE_URL}")
    print(f"Current year detected: {CURRENT_YEAR}")
    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")

    anchors = page.locator("a").all()
    year_links = {}

    for anchor in anchors:
        text = anchor.inner_text().strip()
        href = anchor.get_attribute("href")

        if (
            text.isdigit()
            and len(text) == 4
            and href
            and "passenger-volumes" in href
        ):
            full_url = ("https://www.tsa.gov" + href
                        if href.startswith("/") else href)

            if text not in year_links:
                year_links[text] = full_url
                print(f"  Found year link: {text} → {full_url}")

    return year_links


def scrape_year(page, year, url):
    raw_file = f"raw_data/tsa_{year}_raw.json"

    if os.path.exists(raw_file) and year != CURRENT_YEAR:
        print(f" [{year}] Raw file already exists — skipping.")
        return

    print(f"  [{year}] Scraping {url} ...")
    page.goto(url)
    page.wait_for_load_state("networkidle")

    soup = BeautifulSoup(page.content(), "html.parser")
    tables = soup.find_all("table")

    if not tables:
        print(f" [{year}] No table found — skipping.")
        return

    rows = tables[0].find_all("tr")
    print(f" [{year}] Rows found: {len(rows)}")

    data = []
    for row in rows[1:]:
        cells = row.find_all("td")
        if len(cells) == 2:
            data.append({
                "date": cells[0].get_text(strip=True),
                "travel_numbers": cells[1].get_text(strip=True)
            })

    print(f" [{year}] Records extracted: {len(data)}")

    with open(raw_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

    print(f" [{year}] Saved → {raw_file}")

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        year_links = get_year_links(page)

        if not year_links:
            print("No year links found. Check the TSA page structure.")
            browser.close()
            return

        print(f"\nTotal years discovered: {len(year_links)}")
        print(f"Years: {sorted(year_links.keys())}")
        print(f"Current year (always re-scraped): {CURRENT_YEAR}\n")

        for year in sorted(year_links.keys()):
            scrape_year(page, year, year_links[year])

        browser.close()

    print("\nScraping complete.")

if __name__ == "__main__":
    main()
