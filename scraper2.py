# scraper2.py
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import json, time, os, re, hashlib
from urllib.parse import urljoin, urlparse

# ── Taranacak başlangıç sayfaları ──────────────────────────────
BASLANGIC_SAYFALARI = [
    "https://hastane.selcuk.edu.tr",
    "https://hastane.selcuk.edu.tr/doktorlarimiz",        # ✅ Doktor listesi
    "https://hastane.selcuk.edu.tr/anabilim-dallari",
    "https://hastane.selcuk.edu.tr/poliklinikler",
    "https://hastane.selcuk.edu.tr/iletisim",
    "https://disfakegitim.selcuk.edu.tr",
    "https://disfakegitim.selcuk.edu.tr/bolumler",
    "https://hastane.selcuk.edu.tr/hasta-rehberi",
    "https://hastane.selcuk.edu.tr/merkezlerimiz",
    "https://hastane.selcuk.edu.tr/idari-birimler",
    "https://hastane.selcuk.edu.tr/yonetim",
    "https://hastane.selcuk.edu.tr/vizyon-misyon",
    "https://hastane.selcuk.edu.tr/hastane-ilkokulu",
    "https://hastane.selcuk.edu.tr/tarihce",
    "https://hastane.selcuk.edu.tr/hizli-erisim",
    "https://hastane.selcuk.edu.tr/ihaleler",
]

# ── Sadece bu domainlerde kal ───────────────────────────────────
IZINLI_DOMAINLER = [
    "hastane.selcuk.edu.tr",
    "disfakegitim.selcuk.edu.tr",
]

# ── Bu domain parçalarını içeren adreslere gitme ────────────────
ENGELLENEN_DOMAINLER = [
    "ebys.", "perbis.", "mezun.", "anketler.", "guvenlik.",
    "yayinevi.", "webadmin.", "talep.", "kutuphane.",
    "yemekhane.", "glpi.", "aday.", "ikaf.",
    "kariyer.", "sumeder.", "odeme.", "konukevi.",
    "erasmus.", "kalite.",
]

# ── Bu uzantılı dosyaları atla ──────────────────────────────────
ENGELLENEN_UZANTILAR = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif",
    ".zip", ".doc", ".docx", ".xls", ".xlsx", ".rar", ".mp4", ".mp3"
)

# ── Bu URL kalıplarını içeren sayfaları atla ────────────────────
ENGELLENEN_URL_KALIPLARI = [
    # Eğitim sistemi
    "/course/", "/login", "/user/", "/mod/",
    "/grade/", "/calendar/", "/message/", "/blog/",
    "?lang=", "/enrol/", "/report/", "/admin/",
    # Hastane — içerik dışı sayfalar
    "manset-detay",
    "ihale-detay",
    "haber-detay",
    "duyuru-detay",
    "panel/uploads",
    "etkinlik",
    "galeri",
    "foto",
    "/ihaleler",
    "/haberler",
    "/duyurular",
]

# ── Genel başlıklı menü sayfalarını tanı ───────────────────────
GECERSIZ_BASLIKLAR = [
    "selçuk üniversitesi tıp fakültesi hastanesi",
    "selcuk universitesi tip fakultesi hastanesi",
    "diş hekimliği fakültesi eğitim portalı",
]
MENU_ICERIKLERI = ["menü", "ana sayfa", "menu", "anasayfa", "gebe okulu"]

# ── Durum ───────────────────────────────────────────────────────
ziyaret_edildi   = set()
icerik_hashleri  = set()
toplanan_veriler = []


# ── Yardımcı fonksiyonlar ───────────────────────────────────────

def domain_izinli_mi(url):
    domain = urlparse(url).netloc
    if any(engel in domain for engel in ENGELLENEN_DOMAINLER):
        return False
    return any(izin in domain for izin in IZINLI_DOMAINLER)

def uzanti_engelli_mi(url):
    return url.lower().split("?")[0].endswith(ENGELLENEN_UZANTILAR)

def url_engelli_mi(url):
    return any(kalip in url for kalip in ENGELLENEN_URL_KALIPLARI)

def icerik_hash(metin):
    return hashlib.md5(metin[:400].encode("utf-8")).hexdigest()



def tarayici_baslat():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--lang=tr-TR")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)

def metni_temizle(soup):
    for tag in soup(["nav", "footer", "header", "script",
                     "style", "noscript", "aside", "form", "iframe"]):
        tag.decompose()
    for cls in ["menu", "sidebar", "breadcrumb",
                "pagination", "social", "cookie", "banner"]:
        for el in soup.find_all(class_=re.compile(cls, re.I)):
            el.decompose()
    metin = soup.get_text(separator=" ", strip=True)
    metin = re.sub(r'\s+', ' ', metin).strip()
    return metin

def _linkleri_topla(soup, kaynak_url):
    linkler = []
    for a in soup.find_all("a", href=True):
        tam = urljoin(kaynak_url, a["href"]).split("#")[0].rstrip("/")
        if (tam.startswith("http")
                and domain_izinli_mi(tam)
                and tam not in ziyaret_edildi
                and not uzanti_engelli_mi(tam)
                and not url_engelli_mi(tam)):
            linkler.append(tam)
    return linkler

def sayfayi_isle(driver, url):
    if url in ziyaret_edildi or uzanti_engelli_mi(url) or url_engelli_mi(url):
        return []
    ziyaret_edildi.add(url)

    try:
        driver.get(url)
        try:
            WebDriverWait(driver, 20).until(
                lambda d: len(d.find_element(By.TAG_NAME, "body").text) > 500
            )
            time.sleep(2)
        except Exception:
            time.sleep(3)

        soup = BeautifulSoup(driver.page_source, "html.parser")

        # ── /doktorlarimiz sayfası için özel işlem ──────────────
        if "doktorlarimiz" in url:
            return _doktorlar_sayfasini_isle(soup, url)
        # ────────────────────────────────────────────────────────

        metin = metni_temizle(soup)
        baslik = (driver.title or url).strip()

        if len(metin) < 300:
            print(f"⏭  Çok kısa: {url[:70]}")
            return _linkleri_topla(soup, url)

        h = icerik_hash(metin)
        if h in icerik_hashleri:
            print(f"🔁 Tekrar: {url[:70]}")
            return _linkleri_topla(soup, url)
        icerik_hashleri.add(h)

        toplanan_veriler.append({
            "url": url,
            "baslik": baslik,
            "metin": metin
        })
        print(f"✅ ({len(toplanan_veriler)}) {baslik[:65]}")
        return _linkleri_topla(soup, url)

    except Exception as e:
        print(f"❌ {url[:70]} → {e}")
        return []
    
def _doktorlar_sayfasini_isle(soup, ana_url):
    """
    /doktorlarimiz sayfasındaki her department-card'ı işle.
    Bölüm adı + doktor sayılarını kaydet, bölüm linklerini döndür.
    """
    kartlar = soup.find_all("a", class_="department-card")
    linkler = []
    bolumler = []

    for kart in kartlar:
        bolum_adi = kart.get_text(separator=" ", strip=True)
        bolum_adi = re.sub(r'\s+', ' ', bolum_adi).strip()

        href = kart.get("href", "")
        tam_url = urljoin(ana_url, href).split("#")[0].rstrip("/")

        bolumler.append(bolum_adi)

        if (tam_url.startswith("http")
                and domain_izinli_mi(tam_url)
                and tam_url not in ziyaret_edildi
                and not url_engelli_mi(tam_url)):
            linkler.append(tam_url)

    if bolumler:
        metin = "Selçuk Üniversitesi Tıp Fakültesi Hastanesi Bölümleri ve Doktor Sayıları:\n\n"
        metin += "\n".join(bolumler)

        h = icerik_hash(metin)
        if h not in icerik_hashleri:
            icerik_hashleri.add(h)
            toplanan_veriler.append({
                "url": ana_url,
                "baslik": "Doktorlarımız - Tüm Bölümler",
                "metin": metin
            })
            print(f"✅ ({len(toplanan_veriler)}) Doktorlarımız — {len(bolumler)} bölüm bulundu")

    print(f"   → {len(linkler)} bölüm detay sayfasına gidilecek")
    return linkler

def kaydet():
    os.makedirs("veriler", exist_ok=True)
    with open("veriler/ham_veri.json", "w", encoding="utf-8") as f:
        json.dump(toplanan_veriler, f, ensure_ascii=False, indent=2)
    print(f"\n💾 Kaydedildi: {len(toplanan_veriler)} sayfa")

def main():
    global toplanan_veriler

    # Eski veriyi sil — temiz başla
    if os.path.exists("veriler/ham_veri.json"):
        os.remove("veriler/ham_veri.json")
        print("🗑  Eski veri silindi, sıfırdan başlanıyor.\n")

    print("🚀 Scraper başlatılıyor...")
    driver = tarayici_baslat()

    try:
        bekleyen = list(BASLANGIC_SAYFALARI)

        while bekleyen:
            url = bekleyen.pop(0)
            if url in ziyaret_edildi:
                continue

            yeni = sayfayi_isle(driver, url)

            for u in yeni:
                if u not in ziyaret_edildi and u not in bekleyen:
                    bekleyen.append(u)

            if len(toplanan_veriler) % 20 == 0 and toplanan_veriler:
                kaydet()

            time.sleep(1.2)

    finally:
        driver.quit()
        kaydet()
        print(f"\n✅ Tamamlandı! {len(toplanan_veriler)} benzersiz sayfa.")

if __name__ == "__main__":
    main()