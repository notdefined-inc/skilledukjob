import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sector_enrichment import (  # noqa: E402
    build_sector_enrichment,
    normalize_match_text,
    scan_companies_house_zip,
)
from sponsor_data import load_sponsors  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(
        description="Build IT-sector enrichment for a UK sponsor register."
    )
    parser.add_argument("--sponsors", required=True, help="Path to the sponsor CSV")
    parser.add_argument(
        "--companies-house-zip",
        required=True,
        help="Path to the official Companies House company-data ZIP",
    )
    parser.add_argument("--snapshot-date", required=True, help="Snapshot date, YYYY-MM-DD")
    parser.add_argument("--output", required=True, help="Output enrichment CSV")
    return parser.parse_args()


def main():
    args = parse_args()
    sponsors = load_sponsors(args.sponsors)
    sponsor_name_keys = {
        normalize_match_text(name) for name in sponsors["Organisation Name"].unique()
    }
    candidates, scanned = scan_companies_house_zip(
        args.companies_house_zip,
        sponsor_name_keys,
    )
    enrichment = build_sector_enrichment(
        sponsors,
        candidates,
        snapshot_date=args.snapshot_date,
    )

    output_path = Path(args.output).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    enrichment.to_csv(output_path, index=False)

    matched = enrichment["Company Number"].ne("").sum()
    print(f"Scanned Companies House rows: {scanned:,}")
    print(f"Sponsor organisation/location pairs: {len(enrichment):,}")
    print(f"Matched pairs: {matched:,}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
