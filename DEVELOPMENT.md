# PixaDock — Geliştirici notları

Kullanıcı belgeleri: [README.md](README.md) (English) · [README.tr.md](README.tr.md) (Türkçe).

## Klasör yapısı
```
pixadock.py           başlatıcı (python pixadock.py)
pixadock/             tüm kod (aşağıdaki modül haritası)
tests/                Qt gerektirmeyen testler
build.bat             test + .exe + kurulum dosyası üretir
installer.iss         Inno Setup betiği
icon.ico              uygulama ikonu
```

## Modül haritası (`pixadock/`)
| Modül | Ne yapar |
|---|---|
| `app.py` | Giriş noktası: tek kopya kilidi, hata günlüğü, `QApplication`, kabuğu başlatma |
| `shell.py` | **Kabuk**: ayarlar, ortak pencereler, yoklayıcılar, hava durumu, tema/ölçek uygulaması, ekran başına çubuk yönetimi, yedekleme akışı |
| `bar.py` | Çubuk penceresi (`Taskbar`, ekran başına bir örnek): yerleşim, ikonlar, menüler, zamanlayıcılar |
| `appearance_panel.py` | Görünüm paneli: tema, ölçek, çoklu monitör, ayarları taşıma |
| `startmenu.py` | Başlat menüsü (arama, sabitlenmişler, tüm uygulamalar, güç menüsü) |
| `quick_panel.py` | Hızlı ayarlar: Wi-Fi, Bluetooth, Rahatsız Etmeyin, ses, çıkış cihazı, parlaklık |
| `weather.py`, `calendar_popup.py`, `folder_popup.py`, `settings_panel.py` | Diğer pencereler |
| `panelbase.py` | Çubuğa bağlı açılır paneller için ortak taban (konum, odak kaybında kapanma, Esc) |
| `timer_popup.py`, `calc_popup.py`, `sys_popup.py` | Zamanlayıcı (geri sayım, Pomodoro, kronometre), hesap makinesi, sistem göstergesi ayrıntı penceresi |
| `timers.py`, `calc.py` | Zamanlayıcı durumu ve güvenli ifade değerlendirme (`eval` yok, ast ile) — **Qt'siz** |
| `sysmon.py` | CPU (GetSystemTimes), bellek (GlobalMemoryStatusEx), ağ hızı (GetIfTable) ve 60 saniyelik geçmiş — **Qt'siz** |
| `fullscreen.py` | Tam ekran / oyun algılama (ön plan penceresi monitörü kaplıyor mu, D3D tam ekran, sunum modu) — **Qt'siz** |
| `screenshot.py` | Ekran görüntüsü klasörü ve dosya adları; bölge seçimi Windows Ekran Alıntısı ile — **Qt'siz** |
| `media.py` | Çalan medya ve pil/denetleyici yoklayıcıları (PowerShell) |
| `widgets.py`, `resizing.py`, `qtbase.py` | Ortak arayüz parçaları |
| `theme_core.py` | Tema çekirdeği: ayar doğrulama, renk paleti, QSS dönüştürme, ölçek hesabı — **Qt'siz** |
| `theme.py` | Geçerli tema/ölçek durumu, `ss()` (stili temaya çevirip uygular), `px()` — **Qt'siz** |
| `themefx.py`, `blur.py` | Panel boyama, yuvarlak maske, stilleri yeniden uygulama; Akrilik/Mica (`blur.py` Qt'siz) |
| `backup.py` | Ayarları dışa/içe aktarma (zip paketi, yol belirteçleri, doğrulama) — **Qt'siz** |
| `icons.py`, `icons_win.py` | Vektör ikonlar; Windows dosya/Mağaza/kısayol ikonları |
| `lnk.py`, `shortcuts.py` | `.lnk` çözümleyici (hedef, argüman, çalışma klasörü, ikon) ve kısayol kayıtları — **Qt'siz** |
| `sysctl.py` | Ses (Core Audio/COM), Wi-Fi (WLAN), Rahatsız Etmeyin, parlaklık, radyolar — **Qt'siz** |
| `power.py` | Pil ve gamepad pil bilgisi — **Qt'siz** |
| `updater.py` | Güncelleme denetimi/indirme mantığı — **Qt'siz** |
| `update_ui.py` | Güncelleme arayüzü (sorma, indirme penceresi, kurulumu başlatma) |
| `config.py`, `paths.py`, `winapi.py`, `autostart.py`, `util.py`, `version.py` | Sabitler, veri klasörü yolları ve eski addan taşıma, Win32 yardımcıları, Windows ile başlat, günlük, sürüm |
| `i18n.py`, `i18n_en.py` | Arayüz dili: `tr("…")` ve İngilizce sözlük — **Qt'siz** |

Bağımlılıklar tek yönlüdür (döngü yok): `config/winapi/util/theme_core` → `sysctl/power/lnk/updater/backup/theme` → `icons*/themefx` → `widgets` → paneller → `bar` → `shell` → `app`.
Açılır pencereler çubuğa değil `Shell`'e bağlanır (`self.bar` aslında kabuktur); her çubuk kendi ekranının arayüzünden sorumludur.
Modül eklerken bu sırayı koru; "Qt'siz" modüllere `PyQt6` içe aktarma ekleme (testler Qt olmadan çalışsın).

## Araçlar ve davranış (1.4)
- **Zamanlayıcı:** geri sayım (hazır süreler ya da `12`, `1,5`, `2:30` gibi özel süre), Pomodoro (çalışma/kısa/uzun mola ve tur sayısı ayarlanır, aşamalar kendiliğinden geçer), kronometre. Çalışırken simgede kalan dakika rozeti ve ilerleme halkası görünür; süre dolunca Windows uyarı sesi çalar ve panel odağı çalmadan açılır (tam ekran bir uygulama varsa yalnızca ses).
- **Hesap makinesi:** tuş takımı ya da klavye; `+ − × ÷ ^ %`, parantez, `√`, `sin/cos/tan` (derece), `log`, `ln`. Ondalık için virgül ya da nokta. Sonuca tıklayınca panoya kopyalanır; son 3 işlem görünür.
- **Ekran görüntüsü:** tıklayınca Windows Ekran Alıntısı ile bölge seçilir (panoya kopyalanır). Sağ tık: çubuğun bulunduğu ekranın görüntüsünü `Resimler\Screenshots` klasörüne PNG olarak kaydet (aynı anda panoya da kopyalanır), klasörü aç.
- **Sistem göstergesi:** çubukta CPU ve RAM doluluğu; tıklayınca CPU, bellek ve ağ (indirme/yükleme) için son 60 saniyenin grafikleri. Yalnızca görünürken saniyede bir örnekler.
- **Davranış** (*Çubuk ayarları* paneli): *Simge animasyonları* (üzerine gelince büyüme, tıklayınca zıplama), *Tam ekranda çubuğu gizle* (yalnızca tam ekran uygulamanın bulunduğu ekrandaki çubuk), *Oyun modu* (tam ekranda çalan medya, gamepad pili ve sistem göstergesi yoklamalarını duraklatır). Üçü de varsayılan açık; ayar taşıma paketine dahildir.

## Görünüm ve ayarlar (çubuğa sağ tık → *Görünüm ve tema…*)
- **Tema:** Koyu / Açık / Sistemle aynı; vurgu rengi (8 hazır renk, *Özel…*, *Windows vurgu rengini kullan*); saydamlık (%35-100); arka plan efekti (*Yok / Akrilik / Mica*).
  Arayüz koyu tema renkleriyle yazılmıştır; `theme_core.themed_qss` bu renkleri seçili temaya çevirir. Varsayılan ayarlarda dönüşüm birebir özdeştir (görünüm değişmez).
  Renkli karolar üzerindeki beyaz glifler ve anlamsal renkler (yeşil/sarı/kırmızı pil rengi) açık temada da korunur.
  Akrilik/Mica, Windows'un belgelenmemiş/yeni API'lerine dayanır ve sürüme göre değişir (Mica için Windows 11 22H2+; yoksa Akrilik, o da yoksa efekt uygulanmaz). Görünmüyorsa *Yok* seç.
  Windows 11'in kendi pencere köşesi/kenarlığı kapatılır ve efekt bir kez kullanıldıysa yuvarlak maske korunur (köşelerde iz kalmasın).
  Efekt açıkken zemin biraz saydamlaşır ama okunabilirlik için bir taban vardır (efekt çalışmazsa arkadaki masaüstü yazıyı bastırmasın).
- **Ölçek:** %70-200. Çubuk, ikonlar, ayraçlar, yazılar, pil ve çalan medya birlikte ölçeklenir (açılır pencereler ölçeklenmez).
- **Çoklu monitör:** *Her ekranda ayrı çubuk*. Her ekranın çubuğunun konumu, yapışması, otomatik gizlemesi ve alan ayırması ayrı tutulur; simge sırası, kısayollar, tema ve ölçek ortaktır.
  Monitör takılıp çıkarılınca çubuklar otomatik eklenip kaldırılır. Tek ekranda seçenek pasiftir.
- **Ayarları taşı:** *Dışa aktar* tek bir `.zip` yazar: ayarlar (kısayollar, simge sırası/gizlenenler, Başlat sabitlemeleri, tema, ölçek, hava durumu konumu, güncelleme kaynağı…),
  kısayol kopyaları ve kullanım sayaçları. Pencere konumları (x, y, ekran başına ayarlar) bilgisayara özgü olduğu için dahil edilmez.
  Kullanıcı/AppData yolları `{USERPROFILE}`/`{APPDATA}`/`{SHORTCUTS}` belirteçlerine çevrilir, içe aktarırken bu bilgisayarın yollarıyla doldurulur.
  *İçe aktar* paketi doğrular (güvenli olmayan zip yolları, boyut sınırları, her ayarın türü), önce mevcut ayarların yedeğini `%APPDATA%\PixaDock\backups` altına alır (son 10 yedek saklanır),
  sonra uygular ve hedefi bu bilgisayarda bulunamayan kısayolları listeler. Pakette olmayan ayarlar varsayılana döner (tam kopya).

## Dil (Görünüm ve tema → *Dil*)
Türkçe ve İngilizce. Metinler kodda Türkçe yazılır ve `tr("…")` ile sarılır; `i18n_en.py` İngilizce karşılıklarını tutar.
Aynı Türkçe kelimenin farklı anlamları `"metin||bağlam"` anahtarıyla ayrılır (ör. `"Kapat||güç"` = *Shut down*, `"Kapat"` = *Close*).
Dil, program açılırken okunur; değiştirince program yeniden başlatmayı önerir. Eksik çeviri programı bozmaz (Türkçe görünür);
`tests/test_i18n.py` her anahtarın çevrildiğini, yer tutucuların ve kenar boşluklarının eşleştiğini denetler.
Yeni bir metin eklerken `tr("…")` ile sar ve `i18n_en.py`'ye karşılığını ekle.

## Çalışma alanını ayırma (isteğe bağlı)
Varsayılan olarak kapalı. Görünüm panelinden ya da sağ tık menüsünden açılır; yalnızca çubuk ekranın üstüne/altına yapışıkken ve
otomatik gizleme kapalıyken etkilidir, o kenarda ekran genişliğinde bir şerit ayrılır (maksimize pencereler çubuğun altına girmez).

## Eski adından (Taskbar Dock) geçiş
- Ayar klasörü `%APPDATA%\TaskbarDock` ilk açılışta `%APPDATA%\PixaDock`'a kopyalanır, ayarlardaki eski yollar yeniye çevrilir; eski klasör yedek olarak kalır.
- "Windows ile başlat" kaydı yeni ada taşınır. Eski adla dışa aktarılmış ayar paketleri de içe aktarılabilir.
- Kurulum dosyası eski kurulumun üzerine yükseltme yapar (aynı AppId), eski `TaskbarDock.exe` ve kısayollarını siler.

## Kısayol ekleme davranışı
Çubuğa veya Başlat menüsüne bir `.lnk` (ör. masaüstünden) eklenince kayıt kısayol dosyasına değil **gerçek hedefine** (ör. uygulamanın `.exe`'si) bağlanır;
kısayoldaki argümanlar, çalışma klasörü ve özel ikon da kaydedilir. Böylece masaüstündeki kısayolu silsen de çubuktaki çalışır.
Hedef çözülemezse (Mağaza uygulaması, erişilemeyen ağ yolu) kısayolun bir kopyası `%APPDATA%\PixaDock\shortcuts` altına alınır (kaynak koddan çalışırken program klasörü).
Eski sürümlerde `.lnk` yoluyla eklenmiş kayıtlar program açılışında otomatik olarak gerçek hedefe taşınır (kısayol dosyası hâlâ duruyorsa).
Yükleyicilerin yönettiği Başlat menüsü kısayollarına dokunulmaz.

## Testler
```
python -m unittest discover -s tests -t .
```
Gerçek bir yerel HTTP sunucusuna karşı güncelleyiciyi, sentetik `.lnk` dosyalarını, radyo betiği ayrıştırmayı ve gamepad pil birleştirmesini sınar.
Windows'a özgü API'ler (ses, ekran parlaklığı, Wi-Fi) yalnızca gerçek Windows'ta denenebilir.

## `.exe` ve kurulum dosyası
1. Python 3.10+ ve (kurulum dosyası için) [Inno Setup 6](https://jrsoftware.org/isdl.php) kur.
2. `build.bat` çalıştır → `dist\PixaDock\PixaDock.exe` ve `installer_output\PixaDock-Setup.exe`.

`.exe` sürümü ayarları `%APPDATA%\PixaDock` altında tutar (`pixadock_config.json`, `usage.json`, `error.log`).
İmzasız programlarda Windows SmartScreen uyarı gösterebilir ("Ek bilgi → Yine de çalıştır").

## Otomatik güncelleme
Çubuğa sağ tık → **Güncelleme**: *Şimdi denetle*, *Otomatik denetle (günde bir)*, *Güncelleme kaynağı…*.
Program açıldıktan 8 saniye sonra ve sonra günde bir kez denetler; yeni sürümde sorar: **İndir ve kur / Sürüm sayfasını aç / Bu sürümü atla / Sonra**.
"İndir ve kur" yalnızca `.exe` sürümünde çalışır: kurulum dosyasını indirir, SHA-256'yı doğrular, sessiz kurulumu başlatır ve programı yeniler.
Kaynak koddan çalışırken yalnızca sürüm sayfasını açar.

**Yeni sürüm yayımlama (GitHub):**
1. `pixadock/version.py` içindeki `__version__` değerini artır (ör. `1.2.0`), `build.bat` çalıştır.
2. GitHub'da `v1.2.0` etiketiyle bir **Release** oluştur, `PixaDock-Setup.exe` dosyasını ekle (adında "Setup" geçmeli). GitHub dosya özetini (SHA-256) kendisi üretir ve program bunu doğrular.
3. Programda kaynak olarak `kullanici/depo` gir — ya da `pixadock/config.py` içindeki `UPDATE_SOURCE` değerini doldurup derle, böylece kullanıcılar bir şey ayarlamadan denetler.

**Kendi sunucun:** Kaynak olarak `https://.../latest.json` ver:
```json
{"version": "1.2.0", "url": "https://.../PixaDock-Setup.exe", "notes": "Yenilikler", "page": "https://.../notlar", "sha256": "<hex>", "size": 12345678}
```
`sha256` yoksa program, dosyanın doğrulanamadığını söyleyip kurmadan önce onay ister.

Güvenlik: yalnızca `https`; indirme adresi GitHub ya da bildirimin geldiği sunucu olmalı, yönlendirmeler de aynı kuralla denetlenir. Özet doğrulaması indirme bozulmasına ve yanlış dosyaya karşı korur, ama yayın hesabı ele geçirilirse korumaz — gerçek koruma için kurulum dosyasını kod imzalama sertifikasıyla imzala. Özel (private) depolar desteklenmez.
