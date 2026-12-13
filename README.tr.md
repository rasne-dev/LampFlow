[🇬🇧 English](README.md) | 🇹🇷 **Türkçe**

# LampFlow

Doğrudan **USB HID LampArray (Usage Page `0x59`)** standardı üzerine kurulu, açık kaynak ve sıfır bağımlılıklı Windows RGB kontrolcüsü.

**BIOSTAR B850 / AM5 (`BIOSTAR MSFT 6K7732`)** dahil Windows Dinamik Aydınlatma uyumlu anakart ve kontrolcülerle OpenRGB, SignalRGB veya üretici yazılımlarına gerek kalmadan doğrudan çalışır.

## Özellikler
- **Doğrudan HID LampArray Kontrolü:** `hid.dll` / `setupapi.dll` üzerinden doğrudan donanımla konuşur (ek bağımlılık yok, yönetici izni gerekmez).
- **Çoklu Cihaz Seçimi:** Algılanan tüm HID LampArray cihazlarını (anakart, kontrolcü, klavye, fare) tek tek açıp kapatabileceğin onay kutularıyla listeler; birden fazla cihazı aynı anda senkron kontrol edebilirsin — aynı modelden iki cihaz bile ayrı ayrı yönetilir.
- **Güç ve Ekran Otomasyonu:**
  - **Ekran Kapandığında (`GUID_CONSOLE_DISPLAY_STATE`):** Işıkları kapat, %10'a kıs, özel sabit renge geç veya değiştirme — ekran açıldığında eski efekti otomatik geri yükler.
  - **Uyku Moduna Geçince (`PBT_APMSUSPEND`):** Uykuya girerken LED'leri kapatır, uyanınca yeniden bağlanır.
  - **Kilit Ekranında (`Win+L`):** İsteğe bağlı kapatma veya kısma.
  - **3 Saniyelik Test Butonu:** Ekran kapanma kuralını beklemeden anında test et.
- **Akıcı Efektler (cihazın güncelleme sınırına uyarak en fazla 50 FPS) & Özel Renk Seçici:** Gökkuşağı Dalga, Kutup Işıkları (Aurora), Çift Renk Dalga, Ateş/Şömine, Nefes Alma (algısal gama eğrisiyle), Renk Döngüsü, Sabit Renk, **Canlı Ekran Rengi (Ambilight)** ve Kapalı — hızlı renklerin yanında etkileşimli 2B HSV/RGB/HEX özel renk seçici. Seçilen renk ışıklara hemen uygulanır.
- **Renk Profilleri:** O anki efekti, renkleri, parlaklığı ve hızı bir isimle kaydet; favorilerin arasında listeden geçiş yap.
- **Windows Kullanıcısına Özel Profil & Hızlı Kullanıcı Değiştirme:** Ayarlar (`%APPDATA%\LampFlow\config.json`) ve otomatik başlatma her Windows kullanıcısı için ayrı saklanır; kullanıcı değiştirildiğinde HID kontrolü otomatik devredilir. Son ayarların her açılışta geri yüklenir; kayıt sırasında elektrik gitse bile yedek kopya (`config.json.bak`) ayarlarını korur.
- **Çift Dil Desteği (TR / EN):** Windows dilini otomatik algılar; üst bardan tek tıkla `TR / EN` değiştirilebilir.
- **Sistem Tepsisi & Otomatik Başlatma:** Pencere kapatıldığında sistem tepsisine gizlenir ve Windows başlangıcında otomatik açılabilir. LampFlow tekrar açılmak istendiğinde çalışan pencere öne gelir.
- **Dinamik Aydınlatma Uyarısı:** Windows Dinamik Aydınlatma açıksa (ışıkları LampFlow'dan geri alabilir), ilgili Ayarlar sayfasını açan bir uyarı gösterilir.
- **Tanılama Kaydı:** İsteğe bağlı `debug.log` (ayar klasöründe); ekran/uyku olaylarını ve cihaz bağlantı sorunlarını kaydeder — sorun bildirirken işe yarar.
- **Temiz Çıkış:** Uygulamadan çıkınca ışıklar son karede donmaz; kontrol cihaza / Windows Dinamik Aydınlatma'ya geri verilir.

## Desteklenen Donanımlar
LampFlow, standart **USB HID LampArray** (`UsagePage 0x0059`, `Usage 0x0001` — yani **Windows 11 Dinamik Aydınlatma**) protokolünü destekleyen tüm cihazlarla çalışır.

### Doğrulanmış (Donanımda Test Edildi)
- **BIOSTAR B850MT2-E DJ** (`ENE / BIOSTAR MSFT 6K7732`, `VID_04FB:PID_A072`, 220 LED)

### Uyumlu Olması Beklenenler (Aynı Protokol)
- **BIOSTAR AMD 800 Serisi (AM5):** Windows Dinamik Aydınlatma (`BIOSTAR MSFT` LampArray) destekli B850 / X870 anakartlar
- **BIOSTAR Intel 800 Serisi (LGA 1851):** Windows Dinamik Aydınlatma (`BIOSTAR MSFT` LampArray) destekli B860 / Z890 anakartlar
- **Diğer Markalar & Çevre Birimleri:** **Windows Ayarlar → Kişiselleştirme → Dinamik Aydınlatma** altında görünen tüm anakart, ARGB kontrolcü, klavye ve fareler

> HID LampArray kontrolcüsü içermeyen eski BIOSTAR anakartlar (ör. B550/B650/B660) standart `UsagePage 0x59` arayüzü sunmadıkça desteklenmez. Başka bir modelde test edersen doğrulanan listeye eklemek için issue veya PR açabilirsin.

## İndir (Hazır `.exe`)
Python kurulumuna gerek kalmadan doğrudan çalışan **`LampFlow.exe`** dosyasını [Releases](https://github.com/rasne-dev/LampFlow/releases) sayfasından indirebilirsin.

## Kaynak Koddan Çalıştırma
Windows üzerinde **Python 3.10+** gerektirir (yalnızca Python standart kütüphanesini kullanır):

```powershell
pythonw LampFlow.pyw
```
Hata ayıklama konsoluyla çalıştırmak için:
```powershell
python main.py
```

## `LampFlow.exe` Derleme
```powershell
pip install pyinstaller
.\release.bat
```
Tek dosya çıktı `dist\LampFlow.exe` konumunda oluşturulur. Derlemeden ön kontrol için `.\release.bat --dry-run` kullanabilirsin.

> **Windows 11 Notu:** Windows Dinamik Aydınlatma renkleri eziyorsa **Ayarlar → Kişiselleştirme → Dinamik Aydınlatma → Cihazlarımda Dinamik Aydınlatma kullan** seçeneğini kapat.

## Lisans
MIT Lisansı
