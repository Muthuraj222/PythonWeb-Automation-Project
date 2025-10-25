# ----------------------------------------------------
# automation_script.py - MODIFIED TO SKIP CAPTCHA/SUBMIT AND CONTINUE
# Focuses on aggressive filling and immediate transition to the next site.
# ----------------------------------------------------

import time
import random
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
# Import for automatic ChromeDriver management
from webdriver_manager.chrome import ChromeDriverManager 
from selenium.webdriver.chrome.service import Service as ChromeService
import os 
from selenium.webdriver.chrome.options import Options as ChromeOptions 
from fake_useragent import UserAgent 

# ----------------------------------------------------
# GLOBAL CONFIGURATION AND TOOLS
# ----------------------------------------------------

FIELD_LOCATOR_TERMS = {
    'name': ['name', 'fullname', 'yourname', 'username', 'nom', 'nombre', 'nome', 'vorname', 'ime', 'inputname', 'clientname'],
    'email': ['email', 'useremail', 'inputemail', 'mail', 'correo', 'courriel', 'e-mail', 'emailaddress', 'clientemail', 'contact_email'],
    'contact_no': ['phone', 'contactno', 'tel', 'mobile', 'telefono', 'mobil', 'telefon', 'num', 'userphone', 'phonenumber'],
    'content': ['message', 'content', 'feedback', 'usermessage', 'mensaje', 'nachricht', 'commentaire', 'sondage', 'comments', 'comment'],
}

CONTACT_TERMS = ['contact', 'kontakt', 'contacto', 'contactez', 'nous contacter', 'contatti', 'kontact', '聯絡', 'get in touch', 'reach us'] 

VALIDATION_KEYWORDS = ["captcha", "security", "required", "error", "must be filled", "invalid", "missing field", "reCAPTCHA"]
SUCCESS_KEYWORDS = ["thank you", "success", "message sent", "submitted", "confirmation", "your message has been"]

ua = UserAgent()

# ----------------------------------------------------
# HELPER FUNCTION: Human-like Typing Speed
# ----------------------------------------------------

def human_type(element, text):
    """Types text with random delays between characters."""
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(0.01, 0.05)) 
        
# ----------------------------------------------------
# 1. Configuration and Data Loading
# ----------------------------------------------------

try:
    from personal_data import CONTACT_DETAILS
except ImportError:
    print("FATAL ERROR: Could not find 'personal_data.py'. Please create this file with CONTACT_DETAILS = {...}.")
    exit()

MIN_SUBMISSION_DELAY = 0 

CSV_FILE_NAME = "websites_urls.csv" 
URL_COLUMN_NAME = "URL" 

try:
    df_websites = pd.read_csv(CSV_FILE_NAME)
    if URL_COLUMN_NAME not in df_websites.columns:
        print(f"FATAL ERROR: '{CSV_FILE_NAME}' must contain a column named '{URL_COLUMN_NAME}'.")
        exit()
    website_urls = df_websites[URL_COLUMN_NAME].dropna().tolist()

except FileNotFoundError:
    print(f"FATAL ERROR: Could not find '{CSV_FILE_NAME}'. Please create this file.")
    exit()

if not website_urls:
    print(f"FATAL ERROR: '{CSV_FILE_NAME}' is empty or the '{URL_COLUMN_NAME}' column is empty.")
    exit()

data = CONTACT_DETAILS
print(f"Loaded contact data for: {data.get('name', 'N/A')} / {data.get('email', 'N/A')}")
print(f"Loaded {len(website_urls)} website URLs.\n")


# ----------------------------------------------------
# 2. Core Robust Locator Function (MAX SPEED)
# ----------------------------------------------------

def build_xpath_condition(terms, attribute):
    """Helper to build a lower-cased, translation-based XPath condition string."""
    conditions = [
        f"contains(translate({attribute}, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{term.lower().replace('-', '')}')"
        for term in terms
    ]
    return " or ".join(conditions)

def find_form_field(driver, field_type, input_text):
    """Tries multiple common Selenium locators to find and fill a form field."""
    
    terms = FIELD_LOCATOR_TERMS.get(field_type, [])
    WAIT_TIME = 0.5 
    
    # --- STRATEGY 1: Try common IDs/Names with AGGRESSIVE wait ---
    for common_name in terms:
        for strategy in [By.ID, By.NAME]:
            try:
                field = WebDriverWait(driver, WAIT_TIME).until( 
                    EC.presence_of_element_located((strategy, common_name))
                )
                if field.is_displayed() and field.is_enabled():
                    field.clear() 
                    human_type(field, input_text)
                    return field
            except (TimeoutException, NoSuchElementException):
                continue
    
    # --- STRATEGY 2: Try XPath based on placeholder, attribute, and label text ---
    
    placeholder_condition = build_xpath_condition(terms, '@placeholder')
    attr_condition = build_xpath_condition(terms, '@id') + " or " + build_xpath_condition(terms, '@name')
    label_text_condition = build_xpath_condition(terms, 'text()')
    
    if field_type == 'content':
        xpath_selectors = [
            f"//textarea[{placeholder_condition} or {attr_condition}]",
            f"//label[{label_text_condition}]/following-sibling::textarea",
            "//textarea[not(ancestor::*[@style='display: none' or @aria-hidden='true'])]", 
        ]
    else:
        xpath_selectors = [
            f"//input[{placeholder_condition} or {attr_condition}]",
            f"//label[{label_text_condition}]/following-sibling::input",
            "//input[contains(@type, 'tel') or contains(@type, 'email') or (contains(@type, 'text') and contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'phone')) or (contains(@type, 'text') and contains(translate(@name, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'email'))]"
        ]

    for xpath in xpath_selectors:
        try:
            field = WebDriverWait(driver, WAIT_TIME).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
            if field.is_displayed() and field.is_enabled():
                field.clear() 
                human_type(field, input_text)
                return field
        except (TimeoutException, NoSuchElementException):
            continue
            
    return None


# ----------------------------------------------------
# 3. Automation Loop
# ----------------------------------------------------

def setup_driver():
    """Initializes and returns a configured Chrome WebDriver."""
    options = ChromeOptions()
    
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument(f"user-agent={ua.random}")
    options.add_argument("--start-maximized") 
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    # Browser will be visible
    # options.add_argument('--headless') 

    service = ChromeService(ChromeDriverManager().install()) 
    driver = webdriver.Chrome(service=service, options=options) 
    
    driver.set_page_load_timeout(10) 
    
    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
        'source': '''
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            })
        '''
    })
    return driver

# Initialize WebDriver
try:
    print("Setting up Chrome WebDriver for MAX SPEED (Skipping CAPTCHA)...")
    driver = setup_driver() 
    print("WebDriver initialized successfully.")
except Exception as e:
    print(f"\nFATAL ERROR: Failed to initialize WebDriver.")
    print(f"Error: {type(e).__name__}: {e}")
    print("\n[HINT] Ensure packages are installed and Chrome is updated.")
    exit()

submission_results = []
last_successful_submission_time = 0

for i, url in enumerate(website_urls):
    current_time = time.time()
    
    if current_time - last_successful_submission_time < MIN_SUBMISSION_DELAY:
        time_to_wait = MIN_SUBMISSION_DELAY - (current_time - last_successful_submission_time)
        print(f"\n[RATE LIMIT] Waiting {time_to_wait:.0f}s...")
        time.sleep(time_to_wait)

    start_time = time.time() 
    print(f"\n{'='*70}")
    print(f"Attempting Submission {i + 1}/{len(website_urls)} on: {url}")
    print(f"{'='*70}")
    
    field_status_summary = "N/A"
    result = "SKIPPED_ERROR"
    is_contact_page = False
    
    try:
        # Step 1: Navigate to the URL
        driver.get(url)
        
        # ------------------------------------------------------------------
        # Step 2: Handle "Contact Us" Link
        # ------------------------------------------------------------------
        
        if any(term in driver.current_url.lower() for term in CONTACT_TERMS) or "form" in driver.current_url.lower():
            is_contact_page = True
            print("    Page loaded is likely a contact page (URL match).")

        if not is_contact_page:
            try:
                print("    Attempting to find 'Contact Us' link...")
                contact_xpath_parts = [f"contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{term}')" for term in CONTACT_TERMS]
                contact_link_xpath = "//a[" + " or ".join(contact_xpath_parts) + "] | //button[" + " or ".join(contact_xpath_parts) + "]"
                
                contact_link = WebDriverWait(driver, 5).until( 
                    EC.presence_of_element_located((By.XPATH, contact_link_xpath))
                )
                
                driver.execute_script("arguments[0].scrollIntoView(true);", contact_link)
                driver.execute_script("arguments[0].click();", contact_link)
                
                print("    Navigated to Contact page. Waiting for form elements...")
                WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.TAG_NAME, 'form'))) 
                is_contact_page = True
                
            except (TimeoutException, NoSuchElementException):
                print("    [SKIPPED] Cannot find 'Contact Us' link or form element did not load on target page.")
            except Exception as e:
                print(f"    [SKIPPED] Error clicking Contact link: {e.args[0]}")

        # FAIL-FAST CHECK
        if not is_contact_page:
            result = "SKIPPED_NO_CONTACT_PAGE"
            print(f"    [RESULT] Skipping remaining steps for {url} as no contact form/page was found.")
            continue 

        # ------------------------------------------------------------------
        # STEP 3: Find and Fill Fields
        # ------------------------------------------------------------------

        field_attempt_status = []
        fields_to_fill = [
            ('name', data.get('name', '')), ('email', data.get('email', '')),
            ('contact_no', data.get('contact_no', '')), ('content', data.get('content', ''))
        ]
        
        for field_type, input_text in fields_to_fill:
            if not input_text:
                field_attempt_status.append(f"{field_type.upper()}: N/A (Data Missing)")
                continue

            field_element = find_form_field(driver, field_type, input_text)
            
            if field_element is None:
                field_attempt_status.append(f"{field_type.upper()}: SKIPPED (Not Found)")
            else:
                field_attempt_status.append(f"{field_type.upper()}: FILLED")
        
        field_status_summary = "; ".join(field_attempt_status)
        print(f"    [STATUS] Fields attempted: {field_status_summary}") 

        # ------------------------------------------------------------------
        # 🛑 AUTOMATED SUBMISSION ATTEMPT (NO CAPTCHA SOLVING)
        # ------------------------------------------------------------------
        
        if not any("FILLED" in status for status in field_attempt_status):
            result = "SKIPPED_NO_FIELDS_FOUND"
            print("    [FAILURE] No form fields were successfully located. Skipping submission.")
        
        else:
            submit_button_found = False
            try:
                # 1. Attempt to find the submit button
                submit_xpath = "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'submit') or contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'send')] | //input[@type='submit' or @type='button' and (contains(translate(@value, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'submit') or contains(translate(@value, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'send'))]"
                submit_button = WebDriverWait(driver, 2).until( # Short wait for quick click
                    EC.element_to_be_clickable((By.XPATH, submit_xpath))
                )
                
                # 2. Click the button
                driver.execute_script("arguments[0].click();", submit_button)
                submit_button_found = True
                print("    [SUCCESS] Submit button clicked.")
                
                # 3. Check for immediate success or validation errors (CAPTCHA)
                time.sleep(2) # Short wait for server response
                page_source = driver.page_source.lower()
                
                if any(keyword in page_source for keyword in VALIDATION_KEYWORDS):
                    result = "FAILED_CAPTCHA_OR_VALIDATION"
                    print("    [FAILURE] CAPTCHA or validation error detected after click. Moving on.")
                    # Script will now proceed to the next URL
                elif any(keyword in page_source for keyword in SUCCESS_KEYWORDS):
                    result = "SUBMITTED (BOT CONFIRMED)"
                    last_successful_submission_time = time.time()
                    print("    [RESULT] Form submission is a clear SUCCESS.")
                else:
                    result = "SUBMITTED (UNCERTAIN)"
                    print("    [RESULT] Submission attempted, but confirmation is uncertain.")
            
            except (TimeoutException, NoSuchElementException):
                result = "FAILED_TO_SUBMIT (BUTTON NOT FOUND)"
                print("    [FAILURE] Could not find or click the 'Submit' button.")
            
            except Exception as e:
                result = "GENERIC_SUBMIT_ERROR"
                print(f"    [ERROR] Error during submission: {e}")

    except WebDriverException as e:
        result = "ERROR_WEBSITE_UNREACHABLE"
        print(f"    [ERROR] WebDriver Error on {url}: {type(e).__name__}: {e.msg.splitlines()[0]}")
    except Exception as e:
        result = "GENERIC_ERROR"
        print(f"    [ERROR] An unexpected error occurred on {url}: {type(e).__name__}: {e}")

    # Log the result
    submission_results.append({
        'URL': url, 'Name': data.get('name', 'N/A'), 'Email': data.get('email', 'N/A'), 
        'Field_Status': field_status_summary, 'Result': result
    })
    
    end_time = time.time()
    elapsed_time = end_time - start_time
    print(f"    [TIMING] Automated steps took {elapsed_time:.2f} seconds.")
    
    # IMMEDIATE TRANSITION: No delay between websites
    

# ----------------------------------------------------
# 4. Cleanup and Final Report
# ----------------------------------------------------

driver.quit()

print("\n\n" + "#" * 70)
print("                      AUTOMATION COMPLETE")
print("#" * 70)

df_report = pd.DataFrame(submission_results)
df_report['Field_Status'] = df_report.apply(
    lambda row: 'N/A (Skipped)' if 'ERROR' in row['Result'] or 'SKIPPED' in row['Result'] else row['Field_Status'], axis=1
)
print("\n## Summary Report\n")
print(df_report[['URL', 'Result', 'Field_Status']].to_markdown(index=False)) 

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPORT_FILE_PATH = os.path.join(SCRIPT_DIR, "submission_report.csv")

print(f"\nDetailed report saved to {REPORT_FILE_PATH}")
df_report.to_csv(REPORT_FILE_PATH, index=False)