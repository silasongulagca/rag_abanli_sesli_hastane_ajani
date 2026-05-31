# doktor_duzelt.py
# Mevcut doktorlar_ham.json'u okur, her doktorun sayfasını
# doğru class'lardan parse eder, doktorlar_duzeltilmis.json'a kaydeder.

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import json, time, os, re

# ── Mevcut doktorları yükle ───────────────────────────────────
with open("veriler/doktorlar_ham.json", encoding="utf-8") as f:
    mevcut = json.load(f)
print(f"📂 {len(mevcut)} doktor yüklendi.\n")

# ── Kaldığı yerden devam et ───────────────────────────────────
duzeltilmis = []
islenmis_urller = set()

if os.path.exists("veriler/doktorlar_duzeltilmis.json"):
    with open("veriler/doktorlar_duzeltilmis.json", encoding="utf-8") as f:
        duzeltilmis = json.load(f)
    islenmis_urller = {d["url"] for d in duzeltilmis}
    print(f"📂 {len(duzeltilmis)} doktor zaten işlenmiş, kaldığı yerden devam ediliyor.\n")

# ── Tarayıcı ─────────────────────────────────────────────────
options = Options()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-gpu")
options.add_argument("--ignore-certificate-errors")
options.add_argument("--window-size=1920,1080")
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

def deger_al(soup, label_metni):
    """info-label içinde label_metni geçen info-item'ın info-value'sunu döndür."""
    for item in soup.find_all(class_="info-item"):
        label = item.find(class_="info-label")
        value = item.find(class_="info-value")
        if label and value and label_metni.lower() in label.get_text(strip=True).lower():
            return value.get_text(strip=True)
    return ""

try:
    kalanlar = [d for d in mevcut if d["url"] not in islenmis_urller]
    print(f"⏳ {len(kalanlar)} doktor işlenecek...\n")

    for i, doktor in enumerate(kalanlar):
        url = doktor["url"]
        try:
            driver.get(url)
            try:
                WebDriverWait(driver, 12).until(
                    EC := lambda d: d.find_element(
                        By.CLASS_NAME, "doctor-detail-card"
                    )
                )
                time.sleep(0.8)
            except:
                time.sleep(2)

            soup = BeautifulSoup(driver.page_source, "html.parser")

            # ── Doktor bilgilerini doğru class'lardan çek ──
            isim  = ""
            dept  = ""
            unvan = ""
            bolum = ""
            birim = ""

            el = soup.find(class_="doctor-detail-name")
            if el:
                isim = el.get_text(strip=True)

            el = soup.find(class_="doctor-detail-dept")
            if el:
                dept = el.get_text(strip=True)

            unvan = deger_al(soup, "Ünvan")
            bolum = deger_al(soup, "Ana Bilim Dalı")
            birim = deger_al(soup, "Birim")

            # İsim yoksa ham verideki başlığı kullan
            if not isim:
                isim = doktor["baslik"]

            # ── Temiz metin oluştur ────────────────────────
            temiz = (
                f"Doktor: {isim}\n"
                f"Bölüm: {dept or bolum}\n"
                f"Ünvan: {unvan}\n"
                f"Anabilim Dalı: {bolum}\n"
                f"Birim: {birim}"
            ).strip()

            duzeltilmis.append({
                "url": url,
                "baslik": f"{unvan} {isim}".strip(),
                "metin": temiz
            })

            if (i + 1) % 50 == 0:
                print(f"✅ {i+1}/{len(kalanlar)} işlendi — ara kaydediliyor...")
                with open("veriler/doktorlar_duzeltilmis.json", "w", encoding="utf-8") as f:
                    json.dump(duzeltilmis, f, ensure_ascii=False, indent=2)

            time.sleep(0.6)

        except Exception as e:
            print(f"❌ {url[:70]}: {e}")
            duzeltilmis.append({
                "url": url,
                "baslik": doktor["baslik"],
                "metin": f"Doktor: {doktor['baslik']}"
            })

finally:
    driver.quit()

# ── Son kayıt ────────────────────────────────────────────────
with open("veriler/doktorlar_duzeltilmis.json", "w", encoding="utf-8") as f:
    json.dump(duzeltilmis, f, ensure_ascii=False, indent=2)

print(f"\n🎉 Tamamlandı! {len(duzeltilmis)} doktor → doktorlar_duzeltilmis.json")
print("\nÖrnek kayıt:")
print(json.dumps(duzeltilmis[0], ensure_ascii=False, indent=2))