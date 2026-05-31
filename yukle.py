# yukle.py
import json
import re
import chromadb
from sentence_transformers import SentenceTransformer
import os

print("📦 Model yükleniyor...")
model = SentenceTransformer("paraphrase-multilingual-mpnet-base-v2")

client = chromadb.PersistentClient(path="veriler/chroma_db")
try:
    client.delete_collection("selcuk")
except:
    pass
koleksiyon = client.create_collection("selcuk", metadata={"hnsw:space": "cosine"})

def metni_temizle(metin):
    metin = re.sub(r'\s+', ' ', metin)
    return metin.strip()

def bolum_tespit(baslik, url):
    baslik_lower = baslik.lower()
    url_lower = url.lower()
    for keyword in ["kardiyoloji","nöroloji","ortopedi","üroloji","dahiliye",
                    "pediatri","göz","kbb","dermatoloji","psikiyatri","cerrahi",
                    "diş","ortodonti","radyoloji","onkoloji","kadın","doğum"]:
        if keyword in baslik_lower or keyword in url_lower:
            return keyword
    return "genel"

def metni_parcala(metin, hedef_boyut=500, cakisma=80):
    cumle_ayirac = re.compile(r'(?<=[.!?])\s+')
    cumleler = cumle_ayirac.split(metin)
    parcalar = []
    mevcut = ""
    for cumle in cumleler:
        cumle = cumle.strip()
        if not cumle:
            continue
        if len(mevcut) + len(cumle) > hedef_boyut and mevcut:
            parcalar.append(mevcut.strip())
            if len(mevcut) > cakisma:
                mevcut = mevcut[-cakisma:] + " " + cumle
            else:
                mevcut = cumle
        else:
            mevcut = (mevcut + " " + cumle).strip()
    if mevcut.strip():
        parcalar.append(mevcut.strip())
    return parcalar

# ── Veri yükle ───────────────────────────────────────────────
print("📂 Ham veri okunuyor...")
with open("veriler/ham_veri.json", encoding="utf-8") as f:
    veriler = json.load(f)

if os.path.exists("veriler/doktorlar_duzeltilmis.json"):
    with open("veriler/doktorlar_duzeltilmis.json", encoding="utf-8") as f:
        doktorlar = json.load(f)
    veriler = doktorlar + veriler
    print(f"✅ {len(doktorlar)} doktor verisi eklendi.")

if os.path.exists("veriler/ek_bilgiler.json"):
    with open("veriler/ek_bilgiler.json", encoding="utf-8") as f:
        ek = json.load(f)
    veriler = ek + veriler
    print(f"✅ {len(ek)} ek bilgi eklendi.")

print(f"✅ {len(veriler)} sayfa bulundu. Temizlenip yükleniyor...\n")

# ── Parçalama ────────────────────────────────────────────────
tum_parcalar = []
tum_idler = []
tum_metaveriler = []
parca_sayaci = 0

for i, sayfa in enumerate(veriler):
    ham_metin = sayfa.get("metin", "")

    # ── Doktor kaydı — bölme, direkt ekle ──────────────────
    if "Doktor:" in ham_metin and "Anabilim Dalı:" in ham_metin:
        metin = re.sub(r'\s+', ' ', ham_metin).strip()
        if len(metin) < 10:
            continue
        tum_parcalar.append(metin)
        tum_idler.append(f"sayfa_{i}_parca_0")
        tum_metaveriler.append({
            "url": sayfa.get("url", ""),
            "baslik": sayfa.get("baslik", ""),
            "bolum": bolum_tespit(sayfa.get("baslik", ""), sayfa.get("url", ""))
        })
        parca_sayaci += 1
        continue

    # ── Normal sayfa — temizle ve böl ──────────────────────
    metin = metni_temizle(ham_metin)
    if len(metin) < 100:
        continue

    parcalar = metni_parcala(metin)
    for j, parca in enumerate(parcalar):
        if len(parca.strip()) < 20:
            continue
        tum_parcalar.append(parca)
        tum_idler.append(f"sayfa_{i}_parca_{j}")
        tum_metaveriler.append({
            "url": sayfa.get("url", ""),
            "baslik": sayfa.get("baslik", ""),
            "bolum": bolum_tespit(sayfa.get("baslik", ""), sayfa.get("url", ""))
        })
        parca_sayaci += 1

    if (i + 1) % 100 == 0:
        print(f"📄 {i+1}/{len(veriler)} sayfa işlendi ({parca_sayaci} parça)")

print(f"\n🔢 Toplam {parca_sayaci} parça oluşturuldu.")
print("⏳ ChromaDB'ye yükleniyor...\n")

# ── ChromaDB'ye yükle ────────────────────────────────────────
GRUP_BOYUTU = 100
for start in range(0, len(tum_parcalar), GRUP_BOYUTU):
    bitis = min(start + GRUP_BOYUTU, len(tum_parcalar))
    vektorler = model.encode(tum_parcalar[start:bitis]).tolist()
    koleksiyon.add(
        documents=tum_parcalar[start:bitis],
        embeddings=vektorler,
        ids=tum_idler[start:bitis],
        metadatas=tum_metaveriler[start:bitis]
    )
    print(f"✅ {bitis}/{len(tum_parcalar)} parça yüklendi")

print(f"\n🎉 Tamamlandı! {parca_sayaci} parça ChromaDB'ye kaydedildi.")