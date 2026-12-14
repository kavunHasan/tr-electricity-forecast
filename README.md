# Türkiye Elektrik Tüketimi Tahmini

EPİAŞ Şeffaflık Platformu'nun açık verisiyle Türkiye'nin saatlik elektrik tüketimini tahmin eden, veriden canlı demoya uzanan uçtan uca bir makine öğrenmesi projesi.

## Hat

```
EPİAŞ API ──> veri çekme (ingest) ──> özellik üretimi ──> model (LightGBM)
                                                              │
        GitHub Actions: günlük veri güncelleme + yeniden eğitim
                                                              │
                         FastAPI tahmin servisi <─────────────┘
                                   │
                         Streamlit panosu (canlı demo)
```

## Yol haritası

- [x] Proje iskeleti, EPİAŞ istemcisi, artımlı veri çekme
- [ ] Keşifsel analiz: mevsimsellik, tatiller, bayramlar
- [ ] Özellikler: gecikmeler, takvim, resmî tatiller, hava durumu
- [ ] Temel modeller (naif, mevsimsel naif) ve LightGBM, zaman serisi çapraz doğrulaması
- [ ] FastAPI tahmin servisi
- [ ] Streamlit panosu
- [ ] Docker ve GitHub Actions (test + zamanlanmış yeniden eğitim)
- [ ] Dağıtım

## Veri

| Veri seti | Uç nokta | Birim |
|---|---|---|
| Gerçek zamanlı tüketim | `POST /v1/consumption/data/realtime-consumption` | MWh, saatlik |
| Piyasa Takas Fiyatı (PTF) | `POST /v1/markets/dam/data/mcp` | TL/MWh, saatlik |

Kaynak: [EPİAŞ Şeffaflık Platformu](https://seffaflik.epias.com.tr). API kullanmak için ücretsiz bir EPİAŞ hesabı gerekir.

## Kurulum

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -e .
Copy-Item .env.example .env   # ardından .env içine EPİAŞ kullanıcı bilgilerinizi yazın
```

## Kullanım

```powershell
python -m elecforecast.ingest --start 2022-01-01   # ilk çekim
python -m elecforecast.ingest                      # sonraki çalıştırmalarda kaldığı yerden devam eder
pytest                                             # testler (ağa çıkmaz)
```

Veri `data/raw/` altına parquet olarak kaydedilir. Bu klasör git'e girmez.

## Proje yapısı

```
src/elecforecast/
  config.py    yollar, saat dilimi, .env okuma
  epias.py     EPİAŞ API istemcisi (TGT kimlik doğrulama, parçalı çekme)
  ingest.py    artımlı veri çekme komutu
tests/         sahte HTTP oturumuyla birim testleri
data/          ham ve işlenmiş veri (git dışı)
notebooks/     analiz defterleri
models/        eğitilmiş modeller (git dışı)
```
