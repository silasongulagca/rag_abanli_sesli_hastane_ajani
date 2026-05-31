# temizle.py — bir kez çalıştır, sonra sil
import json
from collections import defaultdict

with open("veriler/ham_veri.json", encoding="utf-8") as f:
    veriler = json.load(f)

print(f"Önce: {len(veriler)} sayfa")

# URL bazında tekrar edenleri at
goruldu = set()
temiz = []
for v in veriler:
    url = v.get("url", "")
    if url not in goruldu:
        goruldu.add(url)
        temiz.append(v)

# İçerik bazında tekrar edenleri at (URL farklı ama metin aynı)
icerik_goruldu = set()
super_temiz = []
for v in temiz:
    metin_parmak = v.get("metin", "")[:200]  # İlk 200 karakter fingerprint
    if metin_parmak not in icerik_goruldu:
        icerik_goruldu.add(metin_parmak)
        super_temiz.append(v)

print(f"Sonra: {len(super_temiz)} sayfa")
print(f"Silinen: {len(veriler) - len(super_temiz)} tekrarlı sayfa")

with open("veriler/ham_veri.json", "w", encoding="utf-8") as f:
    json.dump(super_temiz, f, ensure_ascii=False, indent=2)

print("✅ Temizlendi!")