import time
from scraper import main as run_scraper
from parse_data import main as run_parser
from load_snowflake import main as run_loader

def main():
    start = time.time()

    print("\nScraping opencode.ai/data")
    run_scraper()

    print("\nExtracting data from HTML")
    run_parser()

    print("\nLoading data into Snowflake")
    run_loader()

    elapsed = time.time() - start
    print(f"Pipeline complete in {elapsed:.1f}s")

if __name__ == "__main__":
    main()
