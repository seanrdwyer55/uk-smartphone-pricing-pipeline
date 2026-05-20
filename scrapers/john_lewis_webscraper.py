from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd
import time
import json
import re
import urllib.request
from datetime import datetime

url = "https://www.johnlewis.com/browse/electricals/mobile-phones-accessories/view-all-mobile-phones/apple/google/samsung/_/N-a8vZ1z13zz4Z1z13r1zZ1z13z13?plpView=grid&sortBy=relevance"

def setup(url):
    options = ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    driver = webdriver.Chrome(options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    })
    driver.set_page_load_timeout(180)
    driver.get(url)
    driver.implicitly_wait(10)
    return driver

def scroll_to_load_all(driver):
    driver.execute_script("window.scrollTo(0, 0)")
    time.sleep(1)
    last_height = 0
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(2)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height
    print(f"  Fully scrolled. Page height: {last_height}px")

def get_next_page_url(driver):
    for selector in [
        "a[aria-label='Go to next page']",
        "a[aria-label='Next page']",
        "a[aria-label='next']",
        "a[rel='next']",
    ]:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, selector)
            href = btn.get_attribute('href')
            if href:
                print(f"  Next page: {href}")
                return href
        except:
            pass
    for link in driver.find_elements(By.CSS_SELECTOR, "a"):
        aria = (link.get_attribute('aria-label') or "").lower()
        text = link.get_attribute('textContent').strip().lower()
        if 'next' in aria or text == 'next':
            href = link.get_attribute('href')
            if href:
                print(f"  Next page (scan): {href}")
                return href
    print("  No next page found")
    return None

def extract_product_ids(driver):
    """Extract all product IDs from the listing page using JavaScript"""
    return driver.execute_script(r"""
        const ids = new Set();
        const links = document.querySelectorAll('a[href*="/p"]');
        for (const link of links) {
            const href = link.getAttribute('href') || '';
            const match = href.match(/\/p(\d{6,})/);
            if (match) ids.add(match[1]);
        }
        return Array.from(ids);
    """)

def fetch_product_from_api(product_id):
    """Fetch full product data from John Lewis mobile API"""
    api_url = f"https://api.johnlewis.com/mobile-apps/api/v1/products/{product_id}"
    try:
        req = urllib.request.Request(api_url, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Accept": "application/json"
        })
        resp = urllib.request.urlopen(req, timeout=15)
        return json.loads(resp.read().decode())
    except Exception as e:
        print(f"    API failed for {product_id}: {e}")
        return None

def safe_get_offer(special_offers):
    """Safely extract offer text from special_offers dict"""
    offer_text = ""
    try:
        custom = special_offers.get("customSpecialOffer", {})
        if isinstance(custom, dict) and custom.get("siteDisplayName"):
            offer_text = custom["siteDisplayName"]
    except:
        pass

    if not offer_text:
        try:
            offer = special_offers.get("offer", {})
            if isinstance(offer, dict) and offer.get("siteDisplayName"):
                offer_text = offer["siteDisplayName"]
            elif isinstance(offer, str) and offer:
                offer_text = offer
        except:
            pass

    return offer_text

def parse_product_skus(data):
    """Parse all SKU variants from API response"""
    rows = []

    product_id = data.get("productId", "")
    title = data.get("title", "")
    brand = data.get("brand", {}).get("name", "")
    avg_rating = data.get("averageRating", "")
    num_reviews = data.get("numberOfReviews", "")
    seo_url = data.get("seoURL", "")

    # Get special offer text safely
    special_offers = data.get("specialOffers", {})
    if not isinstance(special_offers, dict):
        special_offers = {}
    offer_text = safe_get_offer(special_offers)
    display_offer = data.get("displaySpecialOffer", "") or ""

    skus = data.get("skus", [])

    if not skus:
        price_data = data.get("price", {})
        if not isinstance(price_data, dict):
            price_data = {}
        rows.append({
            "Product_ID": product_id,
            "SKU_ID": "",
            "Brand": brand,
            "Title": title,
            "SKU_Title": "",
            "Colour": "",
            "Storage": "",
            "Price": price_data.get("now", ""),
            "Was_Price": price_data.get("was", ""),
            "Availability": "",
            "Stock_Level": "",
            "Rating": avg_rating,
            "Review_Count": num_reviews,
            "Offer": display_offer or offer_text,
            "URL": f"https://www.johnlewis.com{seo_url}" if seo_url else "",
        })
        return rows

    for sku in skus:
        try:
            colour = sku.get("color", "")
            storage = sku.get("size", "")
            sku_id = sku.get("id", "")
            sku_title = sku.get("skuTitle", "")

            # Price - try SKU level first, then product level
            sku_price = sku.get("price", {})
            if isinstance(sku_price, dict) and sku_price.get("now"):
                price_now = sku_price.get("now", "")
                price_was = sku_price.get("was", "")
            else:
                price_data = data.get("price", {})
                if not isinstance(price_data, dict):
                    price_data = {}
                price_now = price_data.get("now", "")
                price_was = price_data.get("was", "")

            # Availability
            avail = sku.get("availability", {})
            if not isinstance(avail, dict):
                avail = {}
            avail_status = avail.get("availabilityStatus", "")
            stock_level = avail.get("stockLevel", "")

            rows.append({
                "Product_ID": product_id,
                "SKU_ID": sku_id,
                "Brand": brand,
                "Title": title,
                "SKU_Title": sku_title,
                "Colour": colour,
                "Storage": storage,
                "Price": price_now,
                "Was_Price": price_was,
                "Availability": avail_status,
                "Stock_Level": stock_level,
                "Rating": avg_rating,
                "Review_Count": num_reviews,
                "Offer": display_offer or offer_text,
                "URL": f"https://www.johnlewis.com{seo_url}" if seo_url else "",
            })
        except Exception as e:
            print(f"    Skipped SKU: {e}")
            continue

    return rows

def get_data(url):
    driver = setup(url)

    # Accept cookies
    try:
        btn = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "button#onetrust-accept-btn-handler"))
        )
        time.sleep(3)
        driver.execute_script("arguments[0].click();", btn)
        print("Cookies accepted")
        time.sleep(3)
    except:
        print("No cookies button found")

    # Collect all product IDs from listing pages
    all_product_ids = set()
    page_num = 1

    while True:
        print(f"\n{'='*50}")
        print(f"PAGE {page_num} | URL: {driver.current_url}")
        print(f"{'='*50}")

        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="product-title"]'))
            )
        except:
            print("ERROR: No products found — stopping")
            break

        scroll_to_load_all(driver)

        page_ids = extract_product_ids(driver)
        new_ids = set(page_ids) - all_product_ids
        all_product_ids.update(page_ids)
        print(f"  Found {len(page_ids)} product IDs ({len(new_ids)} new) | Total: {len(all_product_ids)}")

        if len(new_ids) == 0:
            print("  No new products — stopping")
            break

        next_url = get_next_page_url(driver)
        if not next_url:
            print("  No more pages — done")
            break

        driver.get(next_url)
        page_num += 1
        time.sleep(3)

        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="product-title"]'))
            )
        except:
            print("  No products on next page — done")
            break

    driver.quit()

    # Now fetch each product from the API
    print(f"\n{'='*50}")
    print(f"FETCHING {len(all_product_ids)} PRODUCTS FROM API")
    print(f"{'='*50}")

    all_rows = []

    for i, pid in enumerate(sorted(all_product_ids), 1):
        print(f"  [{i}/{len(all_product_ids)}] Fetching {pid}...")
        data = fetch_product_from_api(pid)

        if data:
            rows = parse_product_skus(data)
            all_rows.extend(rows)
            print(f"    {data.get('title', 'Unknown')[:50]} -> {len(rows)} SKUs")

        # Small delay to be respectful to the API
        time.sleep(0.5)

    # Build DataFrame
    df = pd.DataFrame(all_rows)

    print(f"\n{'='*50}")
    print(f"COMPLETE — {len(df)} SKU rows from {len(all_product_ids)} products")
    print(f"{'='*50}")

    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_colwidth', 50)
    pd.set_option('display.width', 200)

    if not df.empty:
        print(df[["Brand", "Title", "Colour", "Storage", "Price", "Availability"]].to_string(index=True))

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    df["timestamp"] = timestamp
    output_path = f"/Users/seandwyer/Webscrapers/john_lewis_{timestamp}.csv"
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"\nSaved to: {output_path}")

if __name__ == "__main__":
    get_data(url)
