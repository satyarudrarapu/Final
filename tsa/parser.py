import os
import pandas as pd

CURRENT_YEAR = str(pd.Timestamp.now().year)

os.makedirs("processed_data", exist_ok=True)

def parse_year(year, raw_file):
    csv_file = f"processed_data/tsa_{year}_clean.csv"

    if os.path.exists(csv_file) and year != CURRENT_YEAR:
        print(f" [{year}] CSV already exists — skipping parse.")
        return pd.read_csv(csv_file, parse_dates=["TRAVEL_DATE"])

    print(f" [{year}] Parsing {raw_file} ...")

    df = pd.read_json(raw_file)

    df.rename(columns={
        "date": "TRAVEL_DATE",
        "travel_numbers": "TRAVEL_NUMBERS"
    }, inplace=True)

    df["TRAVEL_DATE"] = pd.to_datetime(df["TRAVEL_DATE"], format="%m/%d/%Y")
    df["TRAVEL_NUMBERS"] = (
        df["TRAVEL_NUMBERS"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .astype(int)
    )

    df.sort_values("TRAVEL_DATE", inplace=True)
    df.drop_duplicates(subset=["TRAVEL_DATE"], keep="last", inplace=True)
    df.reset_index(drop=True, inplace=True)
    df.to_csv(csv_file, index=False)

    print(f"  [{year}] {len(df)} records saved → {csv_file}")
    return df

def validate(year, df):
    dupes = df["TRAVEL_DATE"].duplicated().sum()
    print(f"  [{year}] Records: {len(df)} | "
          f"First: {df['TRAVEL_DATE'].min().date()} | "
          f"Last: {df['TRAVEL_DATE'].max().date()} | "
          f"Duplicates: {'PASS' if dupes == 0 else f'FAIL ({dupes})'}")

def main():
    raw_files = sorted([
        f for f in os.listdir("raw_data")
        if f.startswith("tsa_") and f.endswith("_raw.json")
    ])

    if not raw_files:
        print("No raw files found in raw_data/. Run scraper.py first.")
        return

    print(f"Raw files found: {raw_files}\n")

    for raw_file_name in raw_files:
        year = raw_file_name.replace("tsa_", "").replace("_raw.json", "")
        raw_path = os.path.join("raw_data", raw_file_name)
        df = parse_year(year, raw_path)
        validate(year, df)

    print(f"\nParsing complete. CSV files saved in: processed_data/")


if __name__ == "__main__":
    main()
