# soru_cevap.py
import chromadb
import requests
from sentence_transformers import SentenceTransformer

print("📦 Sistem başlatılıyor...")

model = SentenceTransformer("paraphrase-multilingual-mpnet-base-v2")

client = chromadb.PersistentClient(path="veriler/chroma_db")
koleksiyon = client.get_collection("selcuk")

print(f"✅ ChromaDB'de {koleksiyon.count()} parça bulundu.")
print("✅ Sistem hazır! Sorunuzu yazın (çıkmak için 'q' yazın)\n")

def ilgili_bilgileri_bul(soru, kac_sonuc=200):
    soru_vektoru = model.encode([soru]).tolist()
    
    # Soru içinde bölüm adı var mı tespit et
    bolum_filtre = None
    bolum_eslesme = {
        "deri ve zührevi": "Deri ve Zührevi Hastalıklar",
        "kardiyoloji": "Kardiyoloji",
        "nöroloji": "Nöroloji",
        "ortopedi": "Ortopedi ve Travmatoloji",
        "iç hastalıkları": "İç Hastalıkları",
        "göz": "Göz Hastalıkları",
        "kulak burun boğaz": "Kulak Burun Boğaz",
        "üroloji": "Üroloji",
        "psikiyatri": "Ruh Sağlığı",
        "ruh sağlığı": "Ruh Sağlığı",
        "çocuk": "Çocuk Sağlığı",
        "genel cerrahi": "Genel Cerrahi",
        "beyin": "Beyin ve Sinir Cerrahisi",
        "göğüs hastalıkları": "Göğüs Hastalıkları",
        "radyoloji": "Radyoloji",
        "fizik tedavi": "Fizik Tedavi",
        "plastik": "Plastik",
        "kalp ve damar": "Kalp ve Damar",
        "kadın": "Kadın Hastalıkları",
        "anestezi": "Anesteziyoloji",





        "adres": "Akademi Mahallesi",
        "telefon": "241 50 00",
        "iletişim": "iletişim",
        "nerede": "Akademi Mahallesi",
        "konum": "Akademi Mahallesi",
        "ulaşım": "ulaşım",
        "otopark": "otopark",
        "çalışma saati": "çalışma saatleri",
        "açılış": "çalışma saatleri",
        "kapanış": "çalışma saatleri",
    }
    
    soru_lower = soru.lower()
    for anahtar, bolum_adi in bolum_eslesme.items():
        if anahtar in soru_lower:
            bolum_filtre = bolum_adi
            print(f"🏥 Bölüm filtresi: {bolum_adi}")
            break

    # Önce tüm sonuçları al
    sonuclar = koleksiyon.query(
        query_embeddings=soru_vektoru,
        n_results=kac_sonuc
    )
    parcalar = sonuclar["documents"][0]
    metaveriler = sonuclar["metadatas"][0]
    mesafeler = sonuclar["distances"][0]

    # Bölüm filtresi varsa sadece o bölümü al
    if bolum_filtre:
        iyi_parcalar = [
            (p, m, meta) for p, m, meta in zip(parcalar, mesafeler, metaveriler)
            if bolum_filtre.lower() in p.lower()
        ]
    else:
        iyi_parcalar = [(p, m, meta) for p, m, meta in
                        zip(parcalar, mesafeler, metaveriler) if m < 0.38]

    if not iyi_parcalar:
        iyi_parcalar = list(zip(parcalar[:5], mesafeler[:5], metaveriler[:5]))

    print("\n── Bulunan chunk'lar ──")
    for idx, (p, m, meta) in enumerate(iyi_parcalar[:10]):
        print(f"[{idx+1}] dist={m:.3f} | {meta.get('baslik','?')[:60]}")
        print(f"     → {p[:120]}...")
    print("────────────────────────\n")

    return [p for p, m, meta in iyi_parcalar], [meta for p, m, meta in iyi_parcalar]

def ollama_ile_cevapla(soru, baglam_parcalari):
    baglam = "\n\n---\n\n".join(baglam_parcalari[:40])  # 40 chunk
    
    prompt = f"""Sen Selçuk Üniversitesi Tıp Fakültesi Hastanesi asistanısın.

KAYNAK METİNLER:
{baglam}

SORU: {soru}

TALİMATLAR:
- Her doktor kaydı "Ünvan: X" satırı içeriyor. Bu satırdaki ünvanı kullan, değiştirme.
- Soruda hangi bölüm soruluyorsa SADECE O BÖLÜMÜN doktorlarını yaz.
- Sırala: Prof.Dr. → Doç.Dr. → Doktor Öğretim Üyesi → Araştırma Görevlisi
- Format: "Ünvan Ad Soyad"
- Listeyi yarıda kesme, tüm doktorları yaz.
- Genel soru ise (randevu, adres vb.) doktor listesi verme, soruyu yanıtla.
- Bilgi yoksa: "Bu konuda bilgi bulunmuyor."

CEVAP:"""

    try:
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3.1:8b",
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,       # 0.0 → 0.1
                    "num_ctx": 8192,          # 4096 → 8192
                    "num_predict": 1024,       # eksikti, ekle
                    "repeat_penalty": 1.1,    # 1.5 çok yüksekti → 1.1
                    "top_p": 0.9,
}
            },
            timeout=120
        )
        if response.status_code == 200:
            return response.json()["response"]
        else:
            return f"Ollama hatası: {response.status_code}"
    except Exception as e:
        return f"Ollama bağlantı hatası: {e}"

def sor(soru):



    soru = soru.lower().strip()
    
    # ── Direkt cevap verilecek sorular ──────────────────
    if any(k in soru for k in ["adres", "nerede", "konum", "nasıl gidilir", "yol tarifi"]):
        print("\n💬 CEVAP:")
        print("Selçuk Üniversitesi Tıp Fakültesi Hastanesi adresi: Akademi Mahallesi Yeni İstanbul Caddesi No:313, Selçuk Üniversitesi Alaeddin Keykubat Yerleşkesi, Selçuklu/Konya 42130.")
        print("Telefon: 0332 241 50 00")
        print("\n" + "="*50)
        return

    if any(k in soru for k in ["telefon", "numara", "ara", "santral"]):
        print("\n💬 CEVAP:")
        print("Selçuk Üniversitesi Tıp Fakültesi Hastanesi telefon numarası: 0332 241 50 00")
        print("Randevu merkezi: 0332 606 05 05")
        print("\n" + "="*50)
        return
    
    if any(k in soru for k in ["acil", "acil servis"]):
        print("\n💬 CEVAP:")
        print("Acil servis 7 gün 24 saat kesintisiz hizmet vermektedir.")
        print("\n" + "="*50)
        return
     # Yaygın yazım hatalarını düzelt
    duzeltmeler = {
        "ramotoloji": "romatoloji",
        "kardyoloji": "kardiyoloji", 
        "noroloji": "nöroloji",
        "ortopedı": "ortopedi",
        "uroloji": "üroloji",
        "goz": "göz",
        "kbb": "kulak burun boğaz",
        "psikiyatri": "psikiyatri",
        "cocuk": "çocuk",
        # ── Halk dilindeki isimler → resmi bölüm adları ──
    "dermatoloji": "deri ve zührevi hastalıklar",
    "romatoloji": "fizik tedavi",        # Romatoloji FTR altında
    "dahiliye": "iç hastalıkları",
    "pediatri": "çocuk sağlığı",
    "psikiyatri": "ruh sağlığı",
    "nöroşirurji": "beyin ve sinir cerrahisi",
    "beyin cerrahisi": "beyin ve sinir cerrahisi",
    "onkoloji": "radyasyon onkolojisi",
    "kalp cerrahisi": "kalp ve damar cerrahisi",
    "plastik cerrahi": "plastik, rekonstrüktif",
    }
    soru_lower = soru.lower()
    for yanlis, dogru in duzeltmeler.items():
        if yanlis in soru_lower:
            soru = soru_lower.replace(yanlis, dogru)
            print(f"📝 Düzeltildi: '{yanlis}' → '{dogru}'")

    print(f"\n🔍 Bilgi aranıyor...")
    parcalar, metaveriler = ilgili_bilgileri_bul(soru)
    print(f"📄 {len(parcalar)} ilgili parça bulundu.")
    print("🤖 Cevap üretiliyor...\n")
    cevap = ollama_ile_cevapla(soru, parcalar)
    print(f"💬 CEVAP:\n{cevap}")
    print("\n" + "="*50)

while True:
    soru = input("\n❓ Sorunuz: ").strip()
    if soru.lower() == "q":
        print("👋 Görüşürüz!")
        break
    if not soru:
        continue
    sor(soru)