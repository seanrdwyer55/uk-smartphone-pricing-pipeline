#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

cd /Users/seandwyer/Webscrapers

source /Users/seandwyer/Webscrapers/venv/bin/activate

python3 currys_scraper.py || true
python3 john_lewis_scraper.py || true
python3 laptops_direct_scraper.py || true
python3 argos_scraper.py || true
python3 upload_to_azure.py || true

echo "All scrapers finished at $(date)" >> /Users/seandwyer/Webscrapers/scraper.log
