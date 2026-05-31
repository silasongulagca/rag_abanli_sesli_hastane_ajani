# parse_test.py
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time

options = Options()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-gpu")
options.add_argument("--ignore-certificate-errors")

driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
driver.get("https://hastane.selcuk.edu.tr/doktorlarimiz?doctor_id=83ba7f4e-d89b-4df2-8031-913933d87e6c")
time.sleep(4)

soup = BeautifulSoup(driver.page_source, "html.parser")
driver.quit()

# Tüm class'ları ve içeriklerini göster
for el in soup.find_all(class_=True):
    cls = " ".join(el.get("class", []))
    metin = el.get_text(strip=True)
    if len(metin) > 3 and len(metin) < 200:
        if any(k in cls.lower() for k in ["detail","info","profile","doctor","card","unvan","bolum","birim","label","value"]):
            print(f"class='{cls}'")
            print(f"  → {metin}")
            print()