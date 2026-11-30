
import os
import re
import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

STATE_FILE = Path("atlas_fiyat.json")

SAYFALAR = {
    "Atlas (1M)": "https://www.kopazar.com/knight-online-gold-bar/atlas-gold-bar",
    "Destan (10M)": "https://www.kopazar.com/knight-online-gold-bar/destan"
}

def fiyat_oku(url):
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    metin = " ".join(soup.stripped_strings)
    metin = re.sub(r"\s+", " ", metin)

    match = re.search(
        r"([\d.,]+)\s*TL\s*Bize Sat.*?"
        r"([\d.,]+)\s*TL\s*Satın Al",
        metin,
        re.IGNORECASE
    )

    if not match:
        raise RuntimeError(f"Fiyat okunamadı: {url}")

    def sayi(deger):
        return float(deger.replace(".", "").replace(",", "."))

    return {
        "bize_sat": sayi(match.group(1)),
        "satin_al": sayi(match.group(2))
    }

def telegram(mesaj):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    response = requests.post(
        url,
        data={"chat_id": CHAT_ID, "text": mesaj},
        timeout=20
    )
    response.raise_for_status()

    if not response.json().get("ok"):
        raise RuntimeError("Telegram mesajı gönderilemedi.")

def main():
    yeni = {}

    for sunucu, url in SAYFALAR.items():
        yeni[sunucu] = fiyat_oku(url)

    eski = None

    if STATE_FILE.exists():
        eski = json.loads(STATE_FILE.read_text(encoding="utf-8"))

    STATE_FILE.write_text(
        json.dumps(yeni, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    if eski is None:
        mesaj = "🟢 GB FİYAT TAKİBİ BAŞLADI\n\n"

        for sunucu, fiyat in yeni.items():
            mesaj += (
                f"{sunucu}\n"
                f"Bize Sat: {fiyat['bize_sat']:.2f} TL\n"
                f"Satın Al: {fiyat['satin_al']:.2f} TL\n\n"
            )

        telegram(mesaj)
        return

    degisiklikler = []

    for sunucu, fiyat in yeni.items():
        for alan, ad in [
            ("bize_sat", "Bize Sat"),
            ("satin_al", "Satın Al")
        ]:
            onceki = eski[sunucu][alan]
            simdiki = fiyat[alan]

            if onceki != simdiki:
                fark = simdiki - onceki
                yon = "yükseldi" if fark > 0 else "düştü"

                degisiklikler.append(
                    f"{sunucu} – {ad}\n"
                    f"Eski: {onceki:.2f} TL\n"
                    f"Yeni: {simdiki:.2f} TL\n"
                    f"Değişim: {abs(fark):.2f} TL {yon}"
                )

    if degisiklikler:
        telegram(
            "🔔 GB FİYATI DEĞİŞTİ!\n\n"
            + "\n\n".join(degisiklikler)
        )

if __name__ == "__main__":
    main()
