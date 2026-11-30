```python
import os
import re
import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

STATE_FILE = Path("atlas_fiyat.json")

KAYNAK = "GBucuz"
KAYNAK_URL = "https://gbucuz.com/knight-online-gb-siteleri/kopazar"

SUNUCULAR = {
    "Atlas (1 GB / 100M)": "Atlas GB YENİ",
    "Destan (1 GB / 100M)": "Destan GB"
}


def sayi_oku(metin):
    eslesme = re.search(r"[\d.]+(?:,\d+)?", metin)

    if not eslesme:
        raise RuntimeError(f"Fiyat çözümlenemedi: {metin}")

    deger = eslesme.group(0)
    return float(deger.replace(".", "").replace(",", "."))


def fiyatlari_oku():
    response = requests.get(
        KAYNAK_URL,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    bulunan = {}

    for tablo in soup.find_all("table"):
        for satir in tablo.find_all("tr"):
            hucreler = satir.find_all(["td", "th"])

            if len(hucreler) < 3:
                continue

            sunucu = hucreler[0].get_text(" ", strip=True)

            for takip_adi, aranan in SUNUCULAR.items():
                if sunucu == aranan:
                    bulunan[ takip_adi ] = {
                        "satin_al": sayi_oku(
                            hucreler[1].get_text(" ", strip=True)
                        ),
                        "bize_sat": sayi_oku(
                            hucreler[2].get_text(" ", strip=True)
                        )
                    }

    if len(bulunan) != len(SUNUCULAR):
        raise RuntimeError(
            "Atlas veya Destan fiyatı bulunamadı. "
            "Kaynak sayfanın yapısı değişmiş olabilir."
        )

    return bulunan


def telegram(mesaj):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    response = requests.post(
        url,
        data={
            "chat_id": CHAT_ID,
            "text": mesaj
        },
        timeout=20
    )

    response.raise_for_status()

    if not response.json().get("ok"):
        raise RuntimeError("Telegram mesajı gönderilemedi.")


def main():
    yeni = fiyatlari_oku()

    eski = None

    if STATE_FILE.exists():
        try:
            veri = json.loads(
                STATE_FILE.read_text(encoding="utf-8")
            )

            if veri.get("_kaynak") == KAYNAK:
                eski = veri

        except (json.JSONDecodeError, AttributeError):
            eski = None

    kaydedilecek = {
        "_kaynak": KAYNAK,
        **yeni
    }

    STATE_FILE.write_text(
        json.dumps(kaydedilecek, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    if eski is None:
        mesaj = (
            "🟢 GB FİYAT TAKİBİ BAŞLADI\n"
            "Kaynak: GBucuz / Kopazar\n"
            "Birim: 1 GB = 100M\n\n"
        )

        for sunucu, fiyat in yeni.items():
            mesaj += (
                f"{sunucu}\n"
                f"Kopazar satış: {fiyat['satin_al']:.2f} TL\n"
                f"Kopazar alış: {fiyat['bize_sat']:.2f} TL\n\n"
            )

        telegram(mesaj)
        return

    degisiklikler = []

    for sunucu, fiyat in yeni.items():
        for alan, ad in [
            ("satin_al", "Kopazar satış"),
            ("bize_sat", "Kopazar alış")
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
```
