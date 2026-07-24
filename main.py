import requests
import time
import sqlite3
import csv
import os

TOKEN = "8822392614:AAEBOQHJ_AGKLqihvR97zn5aSNVYuBx3DDc"
YONETICI_CHAT_ID = "1196550308"  # Logların geleceği senin ID'n

last_update_id = 0
aktif_sinyal = None
uyari_sayaci = 0
son_uyari_zamani = 0

# --- VERİTABANI KURULUMU (SQLITE) ---
def vt_kur():
    conn = sqlite3.connect("loglar.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS loglar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarih TEXT,
            ad_soyad TEXT,
            kullanici_adi TEXT,
            user_id TEXT,
            mesaj TEXT
        )
    ''')
    conn.commit()
    conn.close()

vt_kur()

# MESAJ GÖNDERİCİ
def mesaj_gonder(chat_id, metin):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        requests.post(url, data={"chat_id": chat_id, "text": metin, "parse_mode": "Markdown"}, timeout=5)
    except:
        pass

# TELEGRAM'A EXCEL DOSYASI (.CSV) GÖNDERİCİ
def dosya_gonder(chat_id, dosya_yolu):
    url = f"https://api.telegram.org/bot{TOKEN}/sendDocument"
    try:
        with open(dosya_yolu, 'rb') as doc:
            requests.post(url, data={"chat_id": chat_id}, files={"document": doc}, timeout=10)
    except Exception as e:
        print("Dosya gönderme hatası:", e)

# VERİTABANINA LOG EKLEME VE SANA ANLIK BİLDİRİM ATMA
def log_isle(kullanici_bilgisi, mesaj):
    tarih = time.strftime("%Y-%m-%d %H:%M:%S")
    ad_soyad = f"{kullanici_bilgisi.get('first_name', '')} {kullanici_bilgisi.get('last_name', '')}".strip()
    kullanici_adi = f"@{kullanici_bilgisi.get('username', 'Yok')}"
    user_id = str(kullanici_bilgisi.get('id', ''))

    # 1. Veritabanına Kaydet
    conn = sqlite3.connect("loglar.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO loglar (tarih, ad_soyad, kullanici_adi, user_id, mesaj) VALUES (?, ?, ?, ?, ?)",
                   (tarih, ad_soyad, kullanici_adi, user_id, mesaj))
    conn.commit()
    conn.close()

    # 2. Sana Anlık Log Bildirimi At
    log_metni = (
        f"🕵️‍♂️ **ANLIK KULLANICI LOGU**\n\n"
        f"👤 **Kullanıcı:** {ad_soyad} ({kullanici_adi})\n"
        f"🆔 **User ID:** `{user_id}`\n"
        f"💬 **Mesaj:** `{mesaj}`\n"
        f"⏰ **Tarih:** {tarih}"
    )
    mesaj_gonder(YONETICI_CHAT_ID, log_metni)

# LOGLARI EXCEL DOSYASINA DÖKÜP SANA GÖNDERME
def log_excel_gonder():
    conn = sqlite3.connect("loglar.db")
    cursor = conn.cursor()
    cursor.execute("SELECT tarih, ad_soyad, kullanici_adi, user_id, mesaj FROM loglar")
    satirlar = cursor.fetchall()
    conn.close()

    if not satirlar:
        mesaj_gonder(YONETICI_CHAT_ID, "📊 Henüz kaydedilmiş log verisi yok.")
        return

    dosya_adi = "loglar.csv"
    with open(dosya_adi, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Tarih & Saat", "Ad Soyad", "Kullanici Adi", "User ID", "Komut / Mesaj"])
        writer.writerows(satirlar)

    dosya_gonder(YONETICI_CHAT_ID, dosya_adi)

def mum_verisi_getir():
    try:
        url = "https://api.binance.com/api/v3/klines?symbol=PAXGUSDT&interval=15m&limit=15"
        res = requests.get(url, timeout=5).json()
        klines = []
        for item in res:
            klines.append({
                'open': float(item[1]),
                'high': float(item[2]),
                'low': float(item[3]),
                'close': float(item[4])
            })
        return klines
    except:
        return None

def mum_formasyonu_analiz_et(klines):
    if not klines or len(klines) < 2:
        return "Mum verisi yetersiz."

    son_mum = klines[-1]
    onceki_mum = klines[-2]
    o, h, l, c = son_mum['open'], son_mum['high'], son_mum['low'], son_mum['close']
    po, pc = onceki_mum['open'], onceki_mum['close']

    govde = abs(c - o)
    toplam_boy = h - l
    ust_fitil = h - max(o, c)
    alt_fitil = min(o, c) - l

    formasyon = "Düzeltme / Yatay Akış"
    dizayn = "Nötr Mum Dizaynı"

    if pc < po and c > o and c > po and o < pc:
        formasyon = "🔥 YUTAN BOĞA (Bullish Engulfing)"
        dizayn = "Alıcılar piyasayı tamamen ele geçirdi! Şiddetli alım dalgası var."
    elif alt_fitil > (govde * 2) and ust_fitil < govde:
        formasyon = "🔨 ÇEKİÇ (Dip Tepkisi)"
        dizayn = "Aşağı yönlü baskı reddedildi! Dipte güçlü alıcılar bekliyor."
    elif govde <= (toplam_boy * 0.1):
        formasyon = "⚖️ DOJİ (Kararsızlık)"
        dizayn = "Piyasada alıcı ve satıcı dengede. Kırılım anı yaklaşıyor!"
    elif c > o:
        formasyon = "📈 BOĞA MUMU (Yeşil)"
        dizayn = "Fiyat açılışın üzerinde seyrediyor, yukarı ivme devam ediyor."
    elif c < o:
        formasyon = "📉 AYI MUMU (Kırmızı)"
        dizayn = "Fiyat baskı altında, aşağı yönlü süzülme var."

    return f"📌 **Formasyon:** {formasyon}\n📐 **Dizayn / Yapı:** {dizayn}"

mesaj_gonder(YONETICI_CHAT_ID, "🚀 **Sistem Yeniden Başlatıldı & Aktif!**\n\nBu bot **Tarık Mirşad Çimen** tarafından yapılmıştır.")

while True:
    klines = mum_verisi_getir()
    simdiki_zaman = time.time()

    if klines:
        fiyat = klines[-1]['close']

        try:
            url = f"https://api.telegram.org/bot{TOKEN}/getUpdates?offset={last_update_id + 1}&timeout=1"
            res = requests.get(url, timeout=3).json()
            
            for update in res.get("result", []):
                last_update_id = update["update_id"]
                msg = update.get("message", {})
                gelen = msg.get("text", "").strip()
                gelen_lower = gelen.lower()
                
                kullanici_chat_id = msg.get("chat", {}).get("id")
                kullanici_bilgisi = msg.get("from", {})
                kullanici_adi = kullanici_bilgisi.get("first_name", "Kullanıcı")

                if not gelen or not kullanici_chat_id:
                    continue

                # SANA LOG DOSYASI GÖNDERME KOMUTU (SADECE SEN YAZINCA ÇALIŞIR)
                if str(kullanici_chat_id) == YONETICI_CHAT_ID and gelen_lower in ["log", "loglar", "/log", "/loglar"]:
                    log_excel_gonder()
                    continue

                # KENDİ DIŞINDA BİRİ YAZARSA VERİTABANINA KAYDET VE SANA BİLDİRİM AT
                if str(kullanici_chat_id) != YONETICI_CHAT_ID:
                    log_isle(kullanici_bilgisi, gelen)

                # 1. START
                if gelen_lower in ["/start", "start", "başlat"]:
                    mesaj_gonder(
                        kullanici_chat_id,
                        f"👋 Selam **{kullanici_adi}**!\n\n"
                        f"👑 **ALTIN SİNYAL TAKİP BOTU**\n\n"
                        f"🔥 *Bu bot Tarık Mirşad Çimen tarafından yapılmıştır.*\n\n"
                        f"📌 **Kullanabileceğiniz Komutlar:**\n"
                        f"• `fiyat` : Anlık altın fiyatını gösterir.\n"
                        f"• `işlem` : Şu an ne yapmanız gerektiğini söyler.\n"
                        f"• `durum` : Piyasa durumunu bildirir.\n"
                        f"• `analiz`: Canlı mum dizaynını ve mesafeleri hesaplar.\n"
                        f"• `kasa 50000`: Kasanıza özel bütçe hesabı yapar."
                    )

                # 2. İŞLEM (AGRESİF VE İSME ÖZEL)
                elif gelen_lower in ["islem", "işlem", "/islem", "/işlem"]:
                    if fiyat <= 4000:
                        mesaj_gonder(
                            kullanici_chat_id,
                            f"🚨 **{kullanici_adi.upper()} RAKAM ${fiyat:,.2f}'E DÜŞTÜ!**\n\n"
                            f"🔴 **SAT SAT SAT SAT SAT SAT SAT SAT!**\n\n"
                            f"⚠️ $4,000 desteği kırıldı, durma elindekini hemen boşalt, stop ol!"
                        )
                    elif fiyat >= 4080:
                        mesaj_gonder(
                            kullanici_chat_id,
                            f"🔥 **{kullanici_adi.upper()} RAKAM ${fiyat:,.2f}'E GELDİ!**\n\n"
                            f"🟢 **AL AL AL AL AL AL AL AL AL AL AL!**\n\n"
                            f"🚀 Direnç patladı! Kasanın %50'si ile hemen oyuna gir, kaçırma!"
                        )
                    else:
                        mesaj_gonder(
                            kullanici_chat_id,
                            f"⚪ **{kullanici_adi} Şu An Rakam: ${fiyat:,.2f}**\n\n"
                            f"✋ **DUR BİRAZ, ALMA!** Fiyat $4,000 - $4,080 arasında sıkıştı. Kırılım gelsin haber vereceğim!"
                        )

                # 3. ANALİZ
                elif gelen_lower in ["analiz", "/analiz"]:
                    formasyon_ozet = mum_formasyonu_analiz_et(klines)
                    fark_destek = fiyat - 4000
                    fark_direnc = 4080 - fiyat

                    mesaj_gonder(
                        kullanici_chat_id,
                        f"📊 **{kullanici_adi} İçin Özel Grafik & Dizayn Analizi**\n\n"
                        f"💰 **Mevcut Fiyat:** ${fiyat:,.2f}\n"
                        f"🟢 **Destek ($4,000):** Mesafesi **${fark_destek:.2f}**\n"
                        f"🔴 **Direnç ($4,080):** Mesafesi **${fark_direnc:.2f}**\n\n"
                        f"🔍 **GRAFİK MİMARİSİ VE MUM FORMU:**\n"
                        f"{formasyon_ozet}"
                    )

                # 4. KASA
                elif gelen_lower.startswith("kasa"):
                    parçalar = gelen.split()
                    if len(parçalar) == 2 and parçalar[1].isdigit():
                        toplam_kasa = float(parçalar[1])
                        giris = toplam_kasa * 0.50
                        
                        if fiyat >= 4080:
                            mesaj_gonder(kullanici_chat_id, f"🔥 **{kullanici_adi.upper()} TAM ZAMANI!**\n\n{toplam_kasa:,.2f} TL kasanın **{giris:,.2f} TL**'si ile **AL AL AL AL AL!**")
                        elif fiyat <= 4000:
                            mesaj_gonder(kullanici_chat_id, f"🚨 **{kullanici_adi.upper()} TEHLİKE!**\n\nParanı koru, sakın alma! **SAT SAT SAT!**")
                        else:
                            mesaj_gonder(kullanici_chat_id, f"💼 **{kullanici_adi} İçin Kasa Hesabı ({toplam_kasa:,.2f} TL):**\n\nFiyat ${fiyat:,.2f} seviyesinde. $4,080 kırılınca **{giris:,.2f} TL** ile oyuna gireceğiz. Şimdi bekle!")
                    else:
                        mesaj_gonder(kullanici_chat_id, "⚠️ Örnek kullanım: `kasa 50000`")

                # 5. FİYAT VE DURUM
                elif gelen_lower in ["fiyat", "/fiyat"]:
                    mesaj_gonder(kullanici_chat_id, f"💵 **{kullanici_adi} Canlı Fiyat:** ${fiyat:,.2f}")
                elif gelen_lower in ["durum", "/durum"]:
                    mesaj_gonder(kullanici_chat_id, f"ℹ️ **{kullanici_adi} Piyasa Durumu:** Anlık Fiyat: ${fiyat:,.2f} | Sınırlar: $4,000 - $4,080")

        except Exception as e:
            pass

        # OTOMATİK SİNYAL TACİZİ (DİRENÇ VEYA DESTEK KIRILIRSA SANA GELİR)
        if fiyat <= 4000:
            if aktif_sinyal != "SAT":
                aktif_sinyal = "SAT"
                uyari_sayaci = 0

            if uyari_sayaci < 5 and (simdiki_zaman - son_uyari_zamani >= 900 or uyari_sayaci == 0):
                uyari_sayaci += 1
                mesaj_gonder(
                    YONETICI_CHAT_ID,
                    f"🚨 **DESTEK KIRILDI! [{uyari_sayaci}/5]**\n\n"
                    f"💰 **Fiyat:** ${fiyat:,.2f}\n"
                    f"🔴 **SAT SAT SAT SAT SAT SAT SAT SAT!**\n"
                    f"Düşüş derinleşiyor, parayı kurtar!"
                )
                son_uyari_zamani = simdiki_zaman

        elif fiyat >= 4080:
            if aktif_sinyal != "AL":
                aktif_sinyal = "AL"
                uyari_sayaci = 0

            if uyari_sayaci < 5 and (simdiki_zaman - son_uyari_zamani >= 900 or uyari_sayaci == 0):
                uyari_sayaci += 1
                mesaj_gonder(
                    YONETICI_CHAT_ID,
                    f"🚀 **DİRENÇ PATLADI! [{uyari_sayaci}/5]**\n\n"
                    f"💰 **Fiyat:** ${fiyat:,.2f}\n"
                    f"🟢 **AL AL AL AL AL AL AL AL AL AL AL!**\n"
                    f"Kasanın yarısıyla hemen alım yap!"
                )
                son_uyari_zamani = simdiki_zaman

        elif 4000 < fiyat < 4080 and aktif_sinyal is not None:
            mesaj_gonder(YONETICI_CHAT_ID, f"⚪ Fiyat tekrar nötr bölgeye çekildi (${fiyat:,.2f}). İzlemedeyiz.")
            aktif_sinyal = None
            uyari_sayaci = 0

    time.sleep(2)