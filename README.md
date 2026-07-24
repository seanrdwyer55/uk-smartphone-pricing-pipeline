# UK Smartphone Pricing: Cloud-Based ML Pipeline

An end-to-end Azure pipeline that collects twice-daily smartphone pricing data from four UK retailers (Argos, Currys, John Lewis, Laptops Direct) for cross-retailer price dispersion analysis and ML forecasting.

Developed as a BSc Business Analytics dissertation at the University of East Anglia, 2025–2026.

## Architecture
```
Retailer sites → Selenium scrapers / Mobile API → CSV files
↓
Azure Blob Storage (raw-data container)
↓
Azure Data Factory ETL pipeline
↓
Azure Blob Storage (clean_data container)
↓
Prophet forecasting + XGBoost feature importance + descriptive analysis
```
## Repository structure
```
├── scrapers/                       # Per-retailer data collection
│   ├── argos_scraper.py            # Selenium, listing page pagination
│   ├── currys_scraper.py           # Selenium, listing page pagination
│   ├── john_lewis_scraper.py       # Hybrid Selenium + Mobile API (SKU granularity)
│   └── laptops_direct_scraper.py   # Selenium, listing page pagination
├── azure_upload/
│   └── upload_to_azure.py          # Uploads timestamped CSVs to Blob Storage
├── analysis/
│   ├── prophet_forecasting.py      # Per-product, per-retailer time-series with Easter regressor
│   └── xgboost_feature_importance.py  # Cross-retailer price determination drivers
├── run_all.sh                      # Orchestrates the full scrape + upload cycle
├── com.seandwyer.webscraping.plist # macOS launchd schedule (11:30am, 10pm)
├── requirements.txt                # Python dependencies
├── .env.example                    # Template for environment variables
└── README.md
```
## Setup

1. Clone the repository.
2. Create a Python virtual environment and install dependencies:
```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
```
3. Copy `.env.example` to `.env` and add your Azure storage connection string.
4. Run individual scrapers, the orchestration script, or schedule via launchd.

## Running

A single scrape and upload cycle:
```bash
./run_all.sh
```

To schedule twice-daily on macOS, copy the plist into `~/Library/LaunchAgents/` and load it:
```bash
cp com.seandwyer.webscraping.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.seandwyer.webscraping.plist
```

## Key findings

Over a 6.5-week observation window with twice-daily scrapes:

- **Dispersion:** Cross-retailer dispersion averaged £140.34 (7.62% CV) across 81 matched models. Median £67.08.
- **Retailer tiers:** Argos was cheapest 42.9% of the time, ahead of self-styled budget retailer Laptops Direct (29%). John Lewis 19%, Currys 9.2%.
- **Drivers:** Storage capacity accounted for 81.2% of price determination (XGBoost). Brand outweighed retailer identity (6.6% vs 4.1%).
- **Forecasting:** Prophet achieved 2.56% error on the average product price, improving with an Easter promotional regressor.
- **Lifecycle:** Newer flagship models showed near-0% cross-retailer dispersion. Older models reached 45.67% CV.

## Notes

- The repository contains code only — scraped pricing data is not included.
- Azure Data Factory configurations are not exported here as they contain linked-service credentials.
- All data collected was publicly available pricing information; the project was approved by the UEA ethics committee prior to collection.

## Author

Sean Dwyer — BSc Business Analytics, University of East Anglia (2026)
