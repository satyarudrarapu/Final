import requests
from pathlib import Path

URL = "https://opencode.ai/data/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

def main():
    print("Fetching:", URL)

    response = requests.get(URL, headers=HEADERS, timeout=30)
    response.raise_for_status()

    Path("raw_data").mkdir(exist_ok=True)

    with open("raw_data/opencode_data.html", "w", encoding="utf-8") as f:
        f.write(response.text)

    print(f"Status: {response.status_code} — saved {len(response.text):,} characters")


if __name__ == "__main__":
    main()
