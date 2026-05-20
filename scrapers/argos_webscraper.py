from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, InvalidSessionIdException, WebDriverException
import pandas as pd
import time
from datetime import datetime
import re

url = "https://www.argos.co.uk/browse/technology/mobile-phones-and-accessories/sim-free-phones/c:30147/brands:apple,google,samsung/"

def setup(url):
    options = ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-gpu")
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
    driver.implicitly_wait(3)
    return driver

def scroll_to_load_all(driver):
    driver.execute_script("window.scrollTo(0, 0)")
    time.sleep(1)
    last_height = 0
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height
    print(f"  Fully scrolled. Page height: {last_height}px")

def get_next_page_url(driver):
    """Use aria-label='Go to next page' — the confirmed selector from the diagnostic."""
    try:
        next_btn = driver.find_element(By.CSS_SELECTOR, "a[aria-label='Go to next page']")
        href = next_btn.get_attribute('href')
        if href:
            print(f"  Next page: {href}")
            return href
    except:
        pass
    print("  No next page link found")
    return None

def scrape_page(driver, seen_keys, all_data):
    products = driver.find_elements(By.CSS_SELECTOR, 'div[data-test="component-product-card"]')
    print(f"Products on page: {len(products)}")
    new_this_page = 0

    for product in products:
        try:
            # Product ID from any href in the card
            try:
                html = product.get_attribute('innerHTML')
                match = re.search(r'/product/(\d+)', html)
                product_id = match.group(1) if match else ""
            except (StaleElementReferenceException, WebDriverException):
                product_id = ""

            # Name
            try:
                name = product.find_element(
                    By.CSS_SELECTOR, '[data-test="component-product-card-title"]'
                ).get_attribute('textContent').strip()
            except (NoSuchElementException, StaleElementReferenceException):
                name = ""

            if not name and not product_id:
                continue

            dedup_key = (product_id, name)
            if dedup_key in seen_keys:
                continue

            # Price
            try:
                price = product.find_element(
                    By.CSS_SELECTOR, '.ds-c-price__price'
                ).get_attribute('textContent').strip()
            except (NoSuchElementException, StaleElementReferenceException):
                price = ""

            # Rating — data-star-rating attribute on the ratings element
            try:
                rating = product.find_element(
                    By.CSS_SELECTOR, '[data-test="component-product-card-ratings"]'
                ).get_attribute('data-star-rating') or ""
            except (NoSuchElementException, StaleElementReferenceException):
                rating = ""

            # Review count — parse from ratings element innerHTML or aria-label
            try:
                ratings_el = product.find_element(
                    By.CSS_SELECTOR, '[data-test="component-product-card-ratings"]'
                )
                # Try innerHTML first
                ratings_html = ratings_el.get_attribute('innerHTML')
                count_match = re.search(r'(\d+)\s*review', ratings_html, re.IGNORECASE)
                if not count_match:
                    aria = ratings_el.get_attribute('aria-label') or ""
                    count_match = re.search(r'(\d+)\s*review', aria, re.IGNORECASE)
                review_count = count_match.group(1) if count_match else ""
            except (NoSuchElementException, StaleElementReferenceException):
                review_count = ""

            # Offer
            try:
                offer = product.find_element(
                    By.CSS_SELECTOR, '[data-test="special-offer"]'
                ).get_attribute('textContent').strip()
            except (NoSuchElementException, StaleElementReferenceException):
                offer = ""

            # Monthly payment
            try:
                monthly = product.find_element(
                    By.CSS_SELECTOR, '[data-test="component-product-card-monthly-payment"]'
                ).get_attribute('textContent').strip()
            except (NoSuchElementException, StaleElementReferenceException):
                monthly = ""

            seen_keys.add(dedup_key)
            all_data["Product_ID"].append(product_id)
            all_data["Name"].append(name)
            all_data["Price"].append(price)
            all_data["Rating"].append(rating)
            all_data["Review_Count"].append(review_count)
            all_data["Offer"].append(offer)
            all_data["Monthly_Payment"].append(monthly)
            all_data["URL"].append(f"https://www.argos.co.uk/product/{product_id}")
            new_this_page += 1

            print(f"  [{len(all_data['Name'])}] [{product_id}] {name} | {price} | ★{rating} ({review_count}) | {offer}")
        except (StaleElementReferenceException, InvalidSessionIdException, WebDriverException):
            print("  Skipped product (stale element)")
            continue

    return new_this_page

def get_data(url):
    driver = setup(url)

    all_data = {
        "Product_ID": [], "Name": [], "Price": [], "Rating": [],
        "Review_Count": [], "Offer": [], "Monthly_Payment": [], "URL": []
    }
    seen_keys = set()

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

    page_num = 1

    while True:
        print(f"\n{'='*50}")
        try:
            print(f"PAGE {page_num} | URL: {driver.current_url}")
        except (InvalidSessionIdException, WebDriverException):
            print(f"PAGE {page_num} | Browser session lost — stopping")
            break
        print(f"Scraped so far: {len(all_data['Name'])}")
        print(f"{'='*50}")

        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-test="component-product-card"]'))
            )
        except:
            print("ERROR: No product cards found — stopping")
            break

        scroll_to_load_all(driver)
        new_this_page = scrape_page(driver, seen_keys, all_data)
        print(f"\nNew this page: {new_this_page} | Total: {len(all_data['Name'])}")

        next_url = get_next_page_url(driver)
        if not next_url:
            print("No more pages — done")
            break

        try:
            driver.get(next_url)
        except (InvalidSessionIdException, WebDriverException) as e:
            print(f"Failed to load next page: {e}")
            break

        page_num += 1
        time.sleep(3)

        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-test="component-product-card"]'))
            )
        except:
            print("No products on next page — done")
            break

    df = pd.DataFrame(all_data)
    print(f"\n{'='*50}")
    print(f"COMPLETE — {len(df)} products scraped across {page_num} page(s)")
    print(f"{'='*50}")
    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_colwidth', 60)
    pd.set_option('display.width', 200)
    print(df[["Product_ID", "Name", "Price", "Rating", "Review_Count", "Offer"]].to_string(index=True))

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    df["timestamp"] = timestamp
    for col in df.select_dtypes(include='object').columns:
        df[col] = df[col].astype(str).str.replace('"', 'in', regex=False)
    output_path = f"/Users/seandwyer/Webscrapers/argos_{timestamp}.csv"
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"\nSaved to: {output_path}")

    try:
        driver.quit()
    except:
        pass

if __name__ == "__main__":
    get_data(url)