# selenium_test2.py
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
driver.get("https://hastane.selcuk.edu.tr/doktorlarimiz")
time.sleep(5)

soup = BeautifulSoup(driver.page_source, "html.parser")
driver.quit()

# Doktor adı geçen elementleri bul
print("=== 'doktor' geçen class/id'ler ===")
for el in soup.find_all(class_=True):
    cls = " ".join(el.get("class", []))
    if any(k in cls.lower() for k in ["doktor", "doctor", "card", "liste", "item", "kart"]):
        print(f"<{el.name} class='{cls}'>")
        print(f"  İçerik: {el.get_text()[:100].strip()}")
        print()

# İlk 50 class adını listele
print("\n=== Sayfadaki tüm class adları ===")
classlar = set()
for el in soup.find_all(class_=True):
    for c in el.get("class", []):
        classlar.add(c)
for c in sorted(classlar)[:50]:
    print(c)