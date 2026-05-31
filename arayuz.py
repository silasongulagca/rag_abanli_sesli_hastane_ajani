import asyncio
import os
import tempfile
import warnings
from difflib import get_close_matches
import chromadb
import edge_tts
import gradio as gr
import requests
from sentence_transformers import SentenceTransformer
import whisper

# ── Model yükleme ─────────────────────────────────────────────
print("🎤 Whisper yükleniyor...")
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    whisper_model = whisper.load_model("medium")
print("✅ Whisper hazır.")

embed_model = SentenceTransformer("paraphrase-multilingual-mpnet-base-v2")
client = chromadb.PersistentClient(path="veriler/chroma_db")
koleksiyon = client.get_collection("selcuk")
print(f"✅ Hazır! ({koleksiyon.count()} parça)")

TEMP_DIR = tempfile.gettempdir()

# ── Bölüm sözlüğü ─────────────────────────────────────────────
BOLUM_SOZLUGU = {
    "kardiyoloji": "Kardiyoloji",
    "kalp": "Kardiyoloji",
    "nöroloji": "Nöroloji",
    "noroloji": "Nöroloji",
    "beyin": "Beyin ve Sinir Cerrahisi",
    "nöroşirurji": "Beyin ve Sinir Cerrahisi",
    "sinir cerrahisi": "Beyin ve Sinir Cerrahisi",
    "ortopedi": "Ortopedi ve Travmatoloji",
    "kemik": "Ortopedi ve Travmatoloji",
    "üroloji": "Üroloji",
    "uroloji": "Üroloji",
    "iç hastalıkları": "İç Hastalıkları",
    "dahiliye": "İç Hastalıkları",
    "göz": "Göz Hastalıkları",
    "göz hastalıkları": "Göz Hastalıkları",
    "kulak burun boğaz": "Kulak, Burun ve Boğaz",
    "kbb": "Kulak, Burun ve Boğaz",
    "kulak": "Kulak, Burun ve Boğaz",
    "dermatoloji": "Deri ve Zührevi Hastalıklar",
    "deri": "Deri ve Zührevi Hastalıklar",
    "cildiye": "Deri ve Zührevi Hastalıklar",
    "cilt": "Deri ve Zührevi Hastalıklar",
    "psikiyatri": "Ruh Sağlığı",
    "ruh sağlığı": "Ruh Sağlığı",
    "çocuk": "Çocuk Sağlığı",
    "pediatri": "Çocuk Sağlığı",
    "cocuk": "Çocuk Sağlığı",
    "genel cerrahi": "Genel Cerrahi",
    "kadın": "Kadın Hastalıkları ve Doğum",
    "doğum": "Kadın Hastalıkları ve Doğum",
    "radyoloji": "Radyoloji",
    "röntgen": "Radyoloji",
    "fizik tedavi": "Fizik Tedavi ve Rehabilitasyon",
    "romatoloji": "Fizik Tedavi ve Rehabilitasyon",
    "ftr": "Fizik Tedavi ve Rehabilitasyon",
    "plastik cerrahi": "Plastik, Rekonstrüktif ve Estetik Cerrahi",
    "kalp damar": "Kalp ve Damar Cerrahisi",
    "kalp cerrahisi": "Kalp ve Damar Cerrahisi",
    "onkoloji": "Radyasyon Onkolojisi",
    "kanser": "Radyasyon Onkolojisi",
    "anestezi": "Anesteziyoloji ve Reanimasyon",
    "göğüs hastalıkları": "Göğüs Hastalıkları",
    "akciğer": "Göğüs Hastalıkları",
    "enfeksiyon": "Enfeksiyon Hastalıkları ve Klinik Mikrobiyoloji",
    "acil tıp": "Acil Tıp",
    "patoloji": "Tıbbi Patoloji",
    "nükleer tıp": "Nükleer Tıp",
    "aile hekimliği": "Aile Hekimliği",
    "çocuk cerrahisi": "Çocuk Cerrahisi",
    "göğüs cerrahisi": "Göğüs Cerrahisi",
    "adli tıp": "Adli Tıp",
}


def bolum_bul(soru):
    soru_lower = soru.lower()
    for anahtar, bolum in BOLUM_SOZLUGU.items():
        if anahtar in soru_lower:
            return bolum
    kelimeler = soru_lower.split()
    anahtarlar = list(BOLUM_SOZLUGU.keys())
    for kelime in kelimeler:
        if len(kelime) < 4:
            continue
        eslesme = get_close_matches(kelime, anahtarlar, n=1, cutoff=0.75)
        if eslesme:
            return BOLUM_SOZLUGU[eslesme[0]]
    for i in range(len(kelimeler) - 1):
        ikili = kelimeler[i] + " " + kelimeler[i + 1]
        eslesme = get_close_matches(ikili, anahtarlar, n=1, cutoff=0.75)
        if eslesme:
            return BOLUM_SOZLUGU[eslesme[0]]
    return None


# ── Cevap üretimi ─────────────────────────────────────────────
def soru_cevapla(soru):
    soru_lower = soru.lower().strip()

    if any(
        k in soru_lower
        for k in ["adres", "nerede", "konum", "nasıl gidilir", "yol tarifi"]
    ):
        return (
            "Selçuk Üniversitesi Tıp Fakültesi Hastanesi: Akademi Mahallesi"
            " Yeni İstanbul Caddesi No:313, Alaeddin Keykubat Yerleşkesi,"
            " Selçuklu/Konya 42130. Telefon: 0332 241 50 00"
        )

    if any(k in soru_lower for k in ["telefon", "numara", "santral"]):
        return (
            "Hastane Santral: 0332 241 50 00  |  Randevu Merkezi: 0332 606 05"
            " 05"
        )

    if "acil" in soru_lower and "doktor" not in soru_lower:
        return "Acil servis 7 gün 24 saat kesintisiz hizmet vermektedir."

    vektor = embed_model.encode([soru_lower]).tolist()
    sonuclar = koleksiyon.query(query_embeddings=vektor, n_results=100)
    parcalar = sonuclar["documents"][0]
    mesafeler = sonuclar["distances"][0]

    bolum_filtre = bolum_bul(soru_lower)

    if bolum_filtre:
        iyi_parcalar = [
            p
            for p, m in zip(parcalar, mesafeler)
            if bolum_filtre.lower() in p.lower()
        ]
        num_ctx, num_predict = 8192, 1024
    else:
        iyi_parcalar = [p for p, m in zip(parcalar, mesafeler) if m < 0.38]
        num_ctx, num_predict = 4096, 300

    if not iyi_parcalar:
        iyi_parcalar = parcalar[:5]
        num_ctx, num_predict = 4096, 300

    baglam = "\n---\n".join(iyi_parcalar[:40])

    prompt = f"""Sen Selçuk Üniversitesi Tıp Fakültesi Hastanesi asistanısın.

KAYNAK METİNLER:
{baglam}

SORU: {soru}

TALİMATLAR:
- Doktor kayıtlarında "Ünvan: X" satırı var — o ünvanı kullan, değiştirme.
- Sadece sorulan bölümün doktorlarını listele, başkalarını karıştırma.
- Sırala: Prof.Dr. → Doç.Dr. → Doktor Öğretim Üyesi → Araştırma Görevlisi
- Listeyi yarıda kesme, hepsini yaz.
- Genel soru ise (randevu, çalışma saati vb.) doktor listesi verme.
- Bilgi yoksa: "Bu konuda bilgi bulunmuyor."

CEVAP:"""

    try:
        r = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3.1:8b",
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_ctx": num_ctx,
                    "num_predict": num_predict,
                    "repeat_penalty": 1.1,
                    "top_p": 0.9,
                },
            },
            timeout=120,
        )
        return (
            r.json()["response"].strip()
            if r.status_code == 200
            else "Ollama hatası."
        )
    except Exception as e:
        return f"Bağlantı hatası: {e}"


# ── TTS ───────────────────────────────────────────────────────
def metni_sese_cevir(metin):
    try:
        metin = (
            metin.replace("Prof.Dr.", "Profesör Doktor")
            .replace("Doç.Dr.", "Doçent Doktor")
            .replace("Dr.Öğr.Üyesi", "Doktor Öğretim Üyesi")
            .replace("Dr.", "Doktor")
            .replace("A.D.", "Anabilim Dalı")
        )
        path = os.path.join(TEMP_DIR, "cevap.mp3")

        async def _tts():
            await edge_tts.Communicate(
                metin[:2000], voice="tr-TR-EmelNeural", rate="+5%"
            ).save(path)

        asyncio.run(_tts())
        return path
    except Exception as e:
        print(f"TTS hatası: {e}")
        return None


# ── Geçmiş HTML ───────────────────────────────────────────────
def gecmis_html_olustur(gecmis):
    if not gecmis:
        return "<div class='bos-gecmis'>Henüz arama yapılmadı.</div>"

    html = "<div class='gecmis-liste'>"
    sirali = sorted(
        range(len(gecmis)), key=lambda i: not gecmis[i].get("pinli", False)
    )
    for i in sirali:
        g = gecmis[i]
        pinli = g.get("pinli", False)
        kenar = "#f4a261" if pinli else "#e2e8f0"
        arkaplan = "#fff9f5" if pinli else "#ffffff"
        pin_rozet = "<span class='pin-rozet'>📌</span>" if pinli else ""
        soru_kisa = (g["soru"][:44] + "…") if len(g["soru"]) > 44 else g["soru"]
        cevap_kisa = (
            (g.get("cevap", "")[:58] + "…")
            if len(g.get("cevap", "")) > 58
            else g.get("cevap", "")
        )

        html += f"""
        <div id='gi-{i}' class='gecmis-item' onclick='secItem({i})'
             style='border-left:3px solid {kenar};background:{arkaplan};'>
          <div class='gi-soru'>{pin_rozet}{soru_kisa}</div>
          <div class='gi-cevap'>{cevap_kisa}</div>
        </div>"""
    html += "</div>"
    return html


# ── Event handlers ────────────────────────────────────────────
def yazili_islem(soru, gecmis):
    if not soru.strip():
        return (
            "",
            "Lütfen soru yazın.",
            None,
            gecmis_html_olustur(gecmis),
            gecmis,
        )

    cevap = soru_cevapla(soru)
    ses = metni_sese_cevir(cevap)
    gecmis.append({"soru": soru, "cevap": cevap, "pinli": False})
    return "", cevap, ses, gecmis_html_olustur(gecmis), gecmis


def sesli_islem(ses_dosyasi, gecmis):
    if ses_dosyasi is None:
        return (
            "Ses algılanamadı.",
            "Ses algılanamadı.",
            None,
            None,
            gecmis_html_olustur(gecmis),
            gecmis,
        )

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sonuc = whisper_model.transcribe(
            ses_dosyasi,
            language="tr",
            initial_prompt=(
                "Selçuk Üniversitesi Tıp Fakültesi Hastanesi. Kardiyoloji,"
                " nöroloji, ortopedi, dahiliye, pediatri, göz hastalıkları,"
                " kulak burun boğaz, dermatoloji, psikiyatri. Randevu, doktor,"
                " poliklinik, muayene, ameliyat."
            ),
            condition_on_previous_text=False,
            no_speech_threshold=0.6,
            logprob_threshold=-1.0,
        )

    soru = sonuc["text"].strip()
    if not soru:
        return (
            "Ses anlaşılamadı.",
            "Ses anlaşılamadı.",
            None,
            None,
            gecmis_html_olustur(gecmis),
            gecmis,
        )

    cevap = soru_cevapla(soru)
    ses = metni_sese_cevir(cevap)
    gecmis.append({"soru": soru, "cevap": cevap, "pinli": False})

    return soru, cevap, ses, None, gecmis_html_olustur(gecmis), gecmis


def gecmis_item_yukle(idx_str, gecmis):
    try:
        idx = int(idx_str)
        if 0 <= idx < len(gecmis):
            g = gecmis[idx]
            return g["soru"], g["cevap"]
    except Exception:
        pass
    return "", ""


def gecmis_sil(idx_str, gecmis):
    try:
        idx = int(idx_str)
        if 0 <= idx < len(gecmis):
            gecmis.pop(idx)
    except Exception:
        pass
    return gecmis_html_olustur(gecmis), gecmis, "", "", "-1"


def gecmis_sabitle(idx_str, gecmis):
    try:
        idx = int(idx_str)
        if 0 <= idx < len(gecmis):
            gecmis[idx]["pinli"] = not gecmis[idx].get("pinli", False)
    except Exception:
        pass
    return gecmis_html_olustur(gecmis), gecmis


def tumunu_temizle():
    return gecmis_html_olustur([]), [], "", "", "-1"


# ── CSS ───────────────────────────────────────────────────────
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

*, body, .gradio-container {
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    background-color: #faf8f5;
    box-sizing: border-box;
}

.ana-layout { display: grid; grid-template-columns: 300px 1fr; gap: 20px; max-width: 1400px; margin: 0 auto; padding: 12px; }
.sidebar    { background:#fff; border:1px solid #ede8e3; border-radius:14px; padding:16px; height:fit-content; box-shadow:0 2px 12px rgba(0,0,0,0.06); }

.header { text-align:center; padding-bottom:14px; margin-bottom:18px; border-bottom:2px solid #b5e2fa; }
.header h1 { font-size:20px; color:#1a2e3b; margin:0; }

.btn-gonder  { background:linear-gradient(135deg,#74c69d,#52b788) !important; color:#fff !important; border:none !important; border-radius:10px !important; font-weight:600 !important; font-size:15px !important; }
.btn-sil     { background:#fde8e8 !important; color:#c0392b !important; border:none !important; border-radius:8px !important; font-weight:600 !important; }
.btn-sabitle { background:#fff3e0 !important; color:#e67e22 !important; border:none !important; border-radius:8px !important; font-weight:600 !important; }
.btn-temizle { background:#f0f4f8 !important; color:#555 !important; border:none !important; border-radius:8px !important; }

.gecmis-baslik { font-size:14px; font-weight:700; color:#2d3748; margin-bottom:10px; }
.gecmis-liste  { display:flex; flex-direction:column; gap:7px; max-height:520px; overflow-y:auto; padding-right:4px; }
.gecmis-liste::-webkit-scrollbar { width:4px; }
.gecmis-liste::-webkit-scrollbar-thumb { background:#d1cdc8; border-radius:4px; }

.gecmis-item {
    padding:10px 12px;
    border:1px solid #e2e8f0;
    border-radius:9px;
    cursor:pointer;
    transition:background 0.12s, box-shadow 0.12s;
}
.gecmis-item:hover { background:#f0f7ff !important; box-shadow:0 2px 8px rgba(0,0,0,0.08); }
.gecmis-item.secili { background:#e8f4fd !important; border-color:#90cdf4 !important; }

.gi-soru  { font-size:12px; font-weight:600; color:#2d3748; margin-bottom:3px; }
.gi-cevap { font-size:11px; color:#718096; line-height:1.35; }

.pin-rozet { font-size:10px; background:#f4a261; color:#fff; border-radius:4px; padding:1px 5px; margin-right:5px; }
.bos-gecmis { color:#aaa; text-align:center; padding:30px 10px; font-size:13px; }

/* MİKROFON BUTON DÜZELTMELERİ: Durdur/Devam butonlarını arayüzden temizler */
button[aria-label="Pause"], 
button[aria-label="Resume"],
.subdued.text-sm {
    display: none !important;
}

#gizli-idx { display:none !important; }
"""

# ── JavaScript ────────────────────────────────────────────────
JS = """
() => {
    window.secItem = function(idx) {
        var el = document.querySelector('#gizli-idx textarea');
        if (!el) return;
        el.value = String(idx);
        el.dispatchEvent(new Event('input',  {bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));

        document.querySelectorAll('.gecmis-item').forEach(function(d) {
            d.classList.remove('secili');
        });
        var sel = document.getElementById('gi-' + idx);
        if (sel) sel.classList.add('secili');
    };
}
"""

# ── Arayüz ───────────────────────────────────────────────────
# ÇÖZÜM: css ve js parametreleri Blocks constructor'ından kaldırıldı
with gr.Blocks(title="Tıp Fakültesi Asistanı") as arayuz:
    gecmis_state = gr.State([])
    gizli_idx = gr.Textbox(value="-1", elem_id="gizli-idx", visible=False)

    with gr.Row(elem_classes="ana-layout"):
        # ── Sol: Geçmiş paneli ──────────────────────────────
        with gr.Column(elem_classes="sidebar"):
            gr.HTML("<div class='gecmis-baslik'>📜 Arama Geçmişi</div>")
            gecmis_html = gr.HTML(
                value="<div class='bos-gecmis'>Henüz arama yapılmadı.</div>"
            )

            with gr.Row():
                btn_sil = gr.Button(
                    "🗑️ Seçileni Sil", elem_classes="btn-sil", size="sm"
                )
                btn_sabitle = gr.Button(
                    "📌 Sabitle / Çöz", elem_classes="btn-sabitle", size="sm"
                )

            btn_temizle = gr.Button(
                "🧹 Tümünü Temizle", elem_classes="btn-temizle", size="sm"
            )

        # ── Sağ: Ana içerik ────────────────────────────────
        with gr.Column():
            gr.HTML(
                "<div class='header'><h1>🏥 Selçuk Üniversitesi Tıp Fakültesi"
                " Hastanesi Asistanı</h1></div>"
            )

            with gr.Tabs():
                # ── Yazılı Soru ──
                with gr.Tab("✏️ Yazılı Soru"):
                    yazili_girdi = gr.Textbox(
                        label="Sorunuzu yazın ve Enter'a basın",
                        placeholder=(
                            "Örnek: Kardiyoloji bölümünde hangi doktorlar var?"
                        ),
                        lines=2,
                    )
                    yazili_btn = gr.Button(
                        "Gönder 🚀", elem_classes="btn-gonder"
                    )
                    yazili_cevap = gr.Textbox(
                        label="Cevap", lines=6, interactive=False
                    )
                    yazili_ses = gr.Audio(label="Sesli Cevap", autoplay=True)

                # ── Sesli Soru ──
                with gr.Tab("🎤 Sesli Soru"):
                    # ÇÖZÜM: Kaldırılan show_download_button parametresi silindi
                    ses_girdi = gr.Audio(
                        sources=["microphone"],
                        type="filepath",
                        label="Mikrofona tıklayın ve konuşun",
                    )
                    sesli_btn = gr.Button(
                        "Analiz Et ve Gönder 🚀", elem_classes="btn-gonder"
                    )
                    algilanan = gr.Textbox(
                        label="Algılanan Soru", interactive=False
                    )
                    sesli_cevap = gr.Textbox(
                        label="Cevap", lines=6, interactive=False
                    )
                    sesli_ses = gr.Audio(label="Sesli Cevap", autoplay=True)

    # ── Event Listeners ────────────────────────────────────────

    # Yazılı gönder (buton veya Enter tetikleyicisi kararlı hale getirildi)
    yazili_olaylari = [yazili_btn.click, yazili_girdi.submit]
    for tetikleyici in yazili_olaylari:
        tetikleyici(
            fn=yazili_islem,
            inputs=[yazili_girdi, gecmis_state],
            outputs=[
                yazili_girdi,
                yazili_cevap,
                yazili_ses,
                gecmis_html,
                gecmis_state,
            ],
        )

    sesli_btn.click(
        fn=sesli_islem,
        inputs=[ses_girdi, gecmis_state],
        outputs=[
            algilanan,
            sesli_cevap,
            sesli_ses,
            ses_girdi,
            gecmis_html,
            gecmis_state,
        ],
    )

    gizli_idx.change(
        fn=gecmis_item_yukle,
        inputs=[gizli_idx, gecmis_state],
        outputs=[yazili_girdi, yazili_cevap],
    )

    btn_sil.click(
        fn=gecmis_sil,
        inputs=[gizli_idx, gecmis_state],
        outputs=[
            gecmis_html,
            gecmis_state,
            yazili_girdi,
            yazili_cevap,
            gizli_idx,
        ],
    )

    btn_sabitle.click(
        fn=gecmis_sabitle,
        inputs=[gizli_idx, gecmis_state],
        outputs=[gecmis_html, gecmis_state],
    )

    btn_temizle.click(
        fn=tumunu_temizle,
        outputs=[
            gecmis_html,
            gecmis_state,
            yazili_girdi,
            yazili_cevap,
            gizli_idx,
        ],
    )

if __name__ == "__main__":
    # ÇÖZÜM: CSS ve JS parametreleri Gradio 6.0 standartlarına uygun olarak launch metoduna taşındı
    arayuz.launch(
        server_name="127.0.0.1",
        server_port=7860,
        allowed_paths=[TEMP_DIR],
        css=CSS,
        js=JS,
    )