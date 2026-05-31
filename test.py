# test.py — sadece bir kez çalıştır, sonra sil
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import re, time

options = Options()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("--ignore-certificate-errors")

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=options
)

TESTLER = [
    "https://hastane.selcuk.edu.tr/doktorlarimiz",
    "https://hastane.selcuk.edu.tr/anabilim-dallari",
    "https://hastane.selcuk.edu.tr/poliklinikler",
]

for url in TESTLER:
    driver.get(url)
    time.sleep(5)  # Tam yüklenme için bekle
    
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(driver.page_source, "html.parser")
    
    # Nav/footer temizle
    for tag in soup(["nav", "footer", "header", "script", "style"]):
        tag.decompose()
    
    metin = soup.get_text(separator=" ", strip=True)
    metin = re.sub(r'\s+', ' ', metin).strip()
    
    print(f"\n{'='*60}")
    print(f"URL: {url}")
    print(f"Uzunluk: {len(metin)} karakter")
    print(f"İlk 500 karakter:\n{metin[:500]}")
    print(f"{'='*60}")

driver.quit()