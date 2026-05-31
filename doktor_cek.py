from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import json, time, os, re

options = Options()
options.add_argument("--headless")
options.add_argument("--no-sandbox")
options.add_argument("--disable-gpu")
options.add_argument("--ignore-certificate-errors")
options.add_argument("--window-size=1920,1080")
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

HARFLER = ["a","b","c","ç","d","e","f","g","h","ı","i",
           "k","l","m","n","o","ö","p","r","s","ş","t","u","ü","y","z"]

os.makedirs("veriler", exist_ok=True)
id_dosya_yolu = "veriler/doktor_idleri.json"
veri_dosya_yolu = "veriler/doktorlar_ham.json"

# ── ÖNCEKİ VERİLERİ YÜKLE ────────────────────────────────────
# Daha önce toplanan ID'ler varsa yükle
if os.path.exists(id_dosya_yolu):
    with open(id_dosya_yolu, "r", encoding="utf-8") as f:
        doktor_idler = set(json.load(f))
    print(f"📦 Önceki oturumdan {len(doktor_idler)} adet Doktor ID'si yüklendi.")
else:
    doktor_idler = set()

# Daha önce çekilen detay verileri varsa yükle
if os.path.exists(veri_dosya_yolu):
    with open(veri_dosya_yolu, "r", encoding="utf-8") as f:
        doktor_verileri = json.load(f)
    print(f"📦 Önceki oturumdan {len(doktor_verileri)} adet çekilmiş doktor verisi yüklendi.")
else:
    doktor_verileri = []

# Zaten çekilmiş olan doktorların ID'lerini bir kümede tutalım ki tekrar çekmeyelim
cekilen_idleri_set = set()
for veri in doktor_verileri:
    # URL'den veya doğrudan ID'den eşleştirme yapalım
    # Örn: https://hastane.selcuk.edu.tr/doktorlarimiz?doctor_id=XXXX
    uid_match = re.search(r"doctor_id=([^&]+)", veri["url"])
    if uid_match:
        cekilen_idleri_set.add(uid_match.group(1).strip())

# ── ADIM 1: Tüm doktor UUID'lerini topla ─────────────────────
# Eğer ID'leri zaten topladıysan ve amacın sadece detayları tamamlamaksa 
# bu adımı hızlıca atlayacaktır.
if len(doktor_idler) == 0:
    print("🔍 Doktor ID'leri toplanıyor...")
    for harf in HARFLER:
        sayfa_no = 1
        while True:
            url = f"https://hastane.selcuk.edu.tr/arama?q={harf}&page={sayfa_no}"
            try:
                driver.get(url)
                WebDriverWait(driver, 15).until(
                    lambda d: len(d.find_element(By.TAG_NAME, "body").text) > 300
                )
                time.sleep(1.5)
            except Exception as e:
                print(f"⚠️ Bağlantı hatası veya sayfa yüklenemedi ({harf} - Sayfa {sayfa_no}). Tekrar deneniyor...")
                time.sleep(5)
                continue

            soup = BeautifulSoup(driver.page_source, "html.parser")

            yeni = 0
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "doctor_id=" in href:
                    uid = href.split("doctor_id=")[-1].strip()
                    if uid not in doktor_idler:
                        doktor_idler.add(uid)
                        yeni += 1

            print(f"  '{harf}' sayfa {sayfa_no}: {yeni} yeni ID ({len(doktor_idler)} toplam)")

            if yeni == 0:
                break

            sonraki = None
            for a in soup.find_all("a", href=True):
                metin = a.get_text(strip=True)
                if metin in ["›", "Sonraki", ">>", "İleri"] or f"page={sayfa_no+1}" in a["href"]:
                    sonraki = a["href"]
                    break

            if not sonraki:
                break

            sayfa_no += 1
            time.sleep(1)
            
    # Toplanan tüm ID'leri kalıcı olarak kaydet
    with open(id_dosya_yolu, "w", encoding="utf-8") as f:
        json.dump(list(doktor_idler), f, ensure_ascii=False, indent=2)
    print(f"\n✅ Toplam {len(doktor_idler)} doktor ID'si kaydedildi.")
else:
    print(f"▶️ ID listesi zaten mevcut. Mevcut {len(doktor_idler)} ID üzerinden detay çekme adımına geçiliyor.")

print("📋 Detay sayfaları kontrol ediliyor ve eksikler çekiliyor...\n")

# ── ADIM 2: Her doktorun detay sayfasını çek ─────────────────
for i, uid in enumerate(doktor_idler):
    # EĞER BU DOKTOR DAHA ÖNCE ÇEKİLDİYSE PAS GEÇ
    if uid in cekilen_idleri_set:
        continue

    url = f"https://hastane.selcuk.edu.tr/doktorlarimiz?doctor_id={uid}"
    try:
        driver.get(url)
        try:
            WebDriverWait(driver, 15).until(
                lambda d: len(d.find_element(By.TAG_NAME, "body").text) > 200
            )
            time.sleep(1)
        except:
            time.sleep(2)

        soup = BeautifulSoup(driver.page_source, "html.parser")
        for tag in soup(["nav", "footer", "header", "script", "style"]):
            tag.decompose()

        metin = soup.get_text(separator=" ", strip=True)
        metin = re.sub(r'\s+', ' ', metin).strip()

        isim = ""
        bolum = ""
        unvan = ""

        for el in soup.find_all(["h1", "h2", "h3"]):
            t = el.get_text(strip=True)
            if t and not isim:
                isim = t

        for el in soup.find_all(class_=re.compile(r"detail|info|card|unvan|bolum|birim", re.I)):
            t = el.get_text(separator=" ", strip=True)
            if "anabilim" in t.lower() or "bölüm" in t.lower():
                bolum = t
            if any(u in t for u in ["Prof", "Doç", "Uzm", "Dr."]):
                unvan = t

        doktor_verileri.append({
            "url": url,
            "baslik": f"{isim} - {bolum}".strip(" -"),
            "metin": metin
        })
        
        # Hafızadaki seti de güncelle ki döngü içinde kayma olmasın
        cekilen_idleri_set.add(uid)

        print(f"  ✅ İlerleme: {len(doktor_verileri)}/{len(doktor_idler)} doktor tamamlandı.")

        # HER DOKTORDAN SONRA VEYA ANLIK OLARAK KAYDET (Garanti yöntem)
        # İnternet koptuğu an son çekilen doktor bile kurtarılmış olur.
        with open(veri_dosya_yolu, "w", encoding="utf-8") as f:
            json.dump(doktor_verileri, f, ensure_ascii=False, indent=2)

        time.sleep(0.8)

    except Exception as e:
        print(f"  ❌ {uid} çekilirken hata oluştu (İnternet kesilmiş olabilir): {e}")
        print("  ⏳ 10 saniye bekleniyor ve sıradaki doktora geçiliyor...")
        time.sleep(10)

driver.quit()

print(f"\n🎉 İşlem tamamlandı veya durduruldu! Toplam {len(doktor_verileri)} doktor dosyada kayıtlı.")
print("➡️ Şimdi yukle.py'yi çalıştırabilirsin.")