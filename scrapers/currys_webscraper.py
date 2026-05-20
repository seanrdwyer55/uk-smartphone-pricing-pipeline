from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver import Chrome, ChromeOptions
from selenium.webdriver.support import expected_conditions as EC
import pandas as pd
import time
from datetime import datetime as datetime
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException, InvalidSessionIdException, WebDriverException


url = "https://www.currys.co.uk/phones/mobile-phones/mobile-phones/apple_google_samsung" #Adjustable url for scraping

def setup(url): #Driver setup function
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
    driver.set_page_load_timeout(180)
    driver.get(url)
    driver.implicitly_wait(5)
    return driver

def get_data(url): #Driver function to scrape data and save to csv
    driver = setup(url)
    all_data = {
        "Prices": [],
        "Names": [],
        "Ratings": [],
        "Reviews": [],
        "Offers": [],
        "Alt_Offers": [],
        "Specifications": []
    } #Dictionary of features to be scraped
    max_scraped_items = 239
    try:
            cookies_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button#onetrust-accept-btn-handler"))
            )
            time.sleep(2)
            driver.execute_script("arguments[0].click();", cookies_button) #Clicking as a Java element
    except: print("No cookies button found or already handled")
    time.sleep(2)
        


    while len(all_data["Names"]) < max_scraped_items:
        time.sleep(2)
        
        try:
            products = driver.find_elements(By.CSS_SELECTOR, 'div.product-tile')  #Finds all product tiles on the page
        except (InvalidSessionIdException, WebDriverException):
            print("Browser session lost — saving what we have")
            break
        print(f"Found {len(products)} products on page")
            
        for product in products:
            if len(all_data["Names"]) >= max_scraped_items:
                break
            
            try:
                try:
                    ratings = product.find_element(
                        By.CSS_SELECTOR, "span.average-reviews"
                    ).get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    ratings = ""
                
                try:
                    reviews = product.find_element(
                        By.CSS_SELECTOR, "div.product-tile span.rating-count"
                    ).get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    reviews = ""
                    
                try:
                    offers = product.find_element(
                        By.CSS_SELECTOR, "div.product-tile span.prod-discount"
                    ).get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    offers = ""
                
                try:
                    names = product.find_element(
                        By.CSS_SELECTOR, "div.product-tile h2.pdp-grid-product-name"
                        ).get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    names = ""
                
                try:
                    prices = product.find_element(
                        By.CSS_SELECTOR, "div.product-tile span.value"
                        ).get_attribute('textContent').strip()
                except (NoSuchElementException, StaleElementReferenceException):
                    prices = ""
                    
                try:
                    alt_offers = product.find_element(
                        By.CSS_SELECTOR, "div.product-tile img.productStickerImage"
                        ).get_attribute("alt")
                except (NoSuchElementException, StaleElementReferenceException):
                    alt_offers = ""
                
                try:
                    spec_items = []
                    spec_list = product.find_elements(By.CSS_SELECTOR, "ul.list-of-features li")
                    for li in spec_list:
                        headline = ""
                        value = ""
                        try:
                            headline = li.find_element(By.CSS_SELECTOR, "span.curry-sansreg-headline").get_attribute("textContent").strip()
                        except (NoSuchElementException, StaleElementReferenceException):
                            pass
                        try:
                            value = li.find_element(By.CSS_SELECTOR, "span.curry-sansreg-font").get_attribute("textContent").strip()
                        except (NoSuchElementException, StaleElementReferenceException):
                            pass
                        if headline:
                            spec_items.append(f"{headline} {value}".strip())
                    specifications = " | ".join(spec_items)
                except (NoSuchElementException, StaleElementReferenceException):
                    specifications = ""
                    
                if names:
                    all_data["Names"].append(names)    
                    all_data["Prices"].append(prices)
                    all_data["Ratings"].append(ratings)
                    all_data["Reviews"].append(reviews)
                    all_data["Offers"].append(offers)
                    all_data["Alt_Offers"].append(alt_offers)
                    all_data["Specifications"].append(specifications)
                    print(f"  [{len(all_data['Names'])}] {names[:50]} | {prices} | {offers}")

            except (StaleElementReferenceException, InvalidSessionIdException, WebDriverException):
                print("  Skipped product (session lost)")
                continue
        
        print(f'scraped:{len(all_data["Names"])} items')
    
        try:
            next_button = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "a.page-next"))
                )
            next_button.click()
        except: 
            print("No more pages to scrape")
            break 

    df = pd.DataFrame(all_data)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    df["Timestamp"] = timestamp
    for col in df.select_dtypes(include='object').columns:
        df[col] = df[col].astype(str).str.replace('"', 'in', regex=False)
    df.to_csv(f"/Users/seandwyer/Webscrapers/currys_scraped_data_{timestamp}.csv", index=False, encoding="utf-8-sig")
    print(f"Saved to: /Users/seandwyer/Webscrapers/currys_scraped_data_{timestamp}.csv")
    teardown(driver)
    
def teardown(driver):
    try:
        driver.quit()
    except:
        pass
    
if __name__ == "__main__":
    get_data(url)