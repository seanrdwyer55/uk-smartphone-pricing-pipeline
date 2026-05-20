from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, TimeoutException, InvalidSessionIdException, WebDriverException
import pandas as pd
import time
from datetime import datetime

def setup():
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
    driver.implicitly_wait(10)
    return driver

def load_page_with_retry(driver, url, max_retries=3):
    for attempt in range(max_retries):
        try:
            driver.get(url)
            return True
        except Exception as e:
            print(f"  Page load attempt {attempt + 1} failed: {e}")
            if attempt < max_retries - 1:
                time.sleep(10)
            else:
                print(f"  Failed to load {url} after {max_retries} attempts")
                return False

def get_data():
    base_url = "https://www.laptopsdirect.co.uk/nav/brd/847589/brd/apple/brd/google/pt/smartphones/mc/phones"
    
    driver = setup()

    all_data = {
        "Names": [],
        "Prices": [],
        "Was_Prices": [],
        "Savings": [],
        "Specs": []
    }
    
    scraped_names = set()
    page_num = 1
    max_pages = 15

    while page_num <= max_pages:
        # Build URL with page number
        if page_num == 1:
            url = base_url
        else:
            url = f"{base_url}?pageNumber={page_num}"
        
        print(f"\n{'='*50}")
        print(f"PAGE {page_num} | URL: {url}")
        print(f"{'='*50}")
        
        if not load_page_with_retry(driver, url):
            print("Skipping page due to load failure")
            page_num += 1
            continue

        time.sleep(4)

        # Cookies (only first page)
        if page_num == 1:
            try:
                cookies = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.ID, "onetrust-accept-btn-handler"))
                )
                driver.execute_script("arguments[0].click();", cookies)
                time.sleep(2)
            except:
                print("No cookies button found")

        # Scroll to load products
        for _ in range(3):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1)
        driver.execute_script("window.scrollTo(0, 0)")
        time.sleep(2)

        products = driver.find_elements(By.CSS_SELECTOR, 'div.OfferBox')
        print(f"Found {len(products)} products on page")

        if len(products) == 0:
            print("No products found - stopping")
            break

        new_this_page = 0

        for product in products:
            try:
                # Name
                try:
                    name = product.find_element(By.CSS_SELECTOR, 'a.offerboxtitle').get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    name = ""

                if not name or name in scraped_names:
                    continue

                # Price
                try:
                    price_el = product.find_element(By.CSS_SELECTOR, '.offerprice span')
                    price = price_el.get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    price = ""

                # Was price (savings amount shown before the offer price)
                try:
                    was_el = product.find_element(By.CSS_SELECTOR, 'div.SavingsPrice span')
                    was_price = was_el.get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    was_price = ""
                # Savings
                try:
                    savings = product.find_element(By.CSS_SELECTOR, 'div.SavingsPrice').get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    savings = ""

                # Specs
                try:
                    spec_elements = product.find_elements(By.CSS_SELECTOR, 'span.proddesctitle')
                    specs = " | ".join([el.get_attribute('textContent').strip()[:50] for el in spec_elements if el.get_attribute('textContent').strip()])
                except (NoSuchElementException, StaleElementReferenceException):
                    specs = ""

                scraped_names.add(name)
                all_data["Names"].append(name)
                all_data["Prices"].append(price)
                all_data["Was_Prices"].append(was_price)
                all_data["Savings"].append(savings)
                all_data["Specs"].append(specs)
                new_this_page += 1
                print(f"  {name[:45]}... | {price} | {savings}")
            except (StaleElementReferenceException, InvalidSessionIdException, WebDriverException):
                print("  Skipped product (stale element or session lost)")
                continue

        print(f"\nNew this page: {new_this_page} | Total: {len(all_data['Names'])}")

        # Stop if no new products
        if new_this_page == 0:
            print("No new products - stopping")
            break

        page_num += 1

    # Save CSV
    print(f"\n{'='*50}")
    print(f"COMPLETE - {len(all_data['Names'])} products scraped across {page_num} pages")
    print(f"{'='*50}")

    df = pd.DataFrame(all_data)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    df["Timestamp"] = timestamp
    for col in df.select_dtypes(include='object').columns:
        df[col] = df[col].astype(str).str.replace('"', 'in', regex=False)
    df.to_csv(f"/Users/seandwyer/Webscrapers/laptopsdirect_{timestamp}.csv", index=False, encoding="utf-8-sig")
    print(f"Saved to: /Users/seandwyer/Webscrapers/laptopsdirect_{timestamp}.csv")

    driver.quit()

if __name__ == "__main__":
    get_data()
