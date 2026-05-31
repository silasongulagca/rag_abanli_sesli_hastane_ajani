# kontrol.py
import json

with open("veriler/ham_veri.json", encoding="utf-8") as f:
    veriler = json.load(f)

print(f"Toplam sayfa: {len(veriler)}\n")

# İlk 5 sayfanın içeriğine bak
for v in veriler[:10]:
    print(f"Başlık: {v['baslik']}")
    print(f"URL: {v['url']}")
    print(f"İçerik (ilk 200 kar): {v['metin'][:200]}")
    print("---")