# Multi-Agent Research Assistant + Pixel Office

Yerel bir büyük dil modeli (LLM) kullanarak web araştırması yapan çok ajanlı bir asistan. Beş ajan (Planner, Researcher, Analyst, Writer, Critic) bir konuyu araştırma sorularına böler, web kaynaklarından kanıt toplar, bulguları analiz eder, kaynak gösteren bir rapor yazar ve raporu kaynaklarla karşılaştırarak denetler. Pixel Office arayüzünden ajanların çalışmasını canlı izleyebilirsiniz.

## Özellikler

- Beş ajanlı araştırma ekibi: Planner, Researcher, Analyst, Writer, Critic
- Ollama üzerinden yerel LLM; ajan başına farklı model seçilebilir
- Web araması (Tavily API, yedek olarak DuckDuckGo ve diğer arama motorları) ve sayfa metni okuma (trafilatura)
- Her bulguda numaralı kaynak atfı (`[1]`, `[2]` …) ve otomatik kaynakça
- Critic denetimi: desteksiz iddiaları bulur, Writer raporu bir tur düzeltir
- LLM'e bırakılmayan kod kontrolleri: geçersiz atıflar, kaynakta geçmeyen sayılar, Critic'in yanlış alarmları, düzeltilmeyen cümleler
- Critic → Researcher geri besleme döngüsü: doğrulanamayan iddialar için ek arama
- Pixel Office arayüzünde ajanların çalışma durumunu izleme (opsiyonel)
- PDF / Markdown rapor çıktısı, araştırma geçmişi, ajan ara çıktıları ve süreleri
- Değerlendirme betiği ve birim testleri

## Mimari

```mermaid
flowchart LR
    U[Kullanıcı: konu] --> P[Planner<br/>3 araştırma sorusu]
    P --> S[(Web araması<br/>+ sayfa okuma)]
    S --> R[Researcher<br/>atıflı bulgular]
    R --> A[Analyst<br/>temalar, çelişkiler]
    A --> W[Writer<br/>yapılandırılmış rapor]
    W --> K{{Kod kontrolleri<br/>atıf + sayı}}
    K --> C[Critic<br/>kaynaklarla karşılaştır]
    C -->|doğrulanamayan iddia + sorgu| R2[Researcher<br/>ek arama]
    R2 --> W2[Writer<br/>revizyon]
    C -->|sorun var| W2
    W2 --> V{{Kod kontrolleri<br/>revizyon gerçekten düzeltti mi?}}
    V --> O[Rapor + kaynakça]
```

Akış Python'da (`src/crew.py`) bilinçli olarak sabit tutuldu: küçük yerel modeller (3B) kendi başına görev dağıtıp araç çağırırken güvenilir değil. Bu nedenle sıralama ve doğrulama kodda; ajanlara otonomi yalnızca fayda sağladığı yerde veriliyor. Critic hangi iddiaların doğrulanamadığına ve ne aranacağına karar veriyor, Researcher bu sorgularla yeniden arıyor. Kodla kontrol edilebilen her şey (atıf numarası var mı, sayı kaynakta geçiyor mu, revizyon işaretlenen cümleyi değiştirdi mi) LLM'e bırakılmıyor (`src/review.py`).

| Ajan | Görevi | Model |
|---|---|---|
| Planner | Konuyu 3 aranabilir araştırma sorusuna böler | `OLLAMA_MODEL` |
| Researcher | Kaynaklardan atıflı bulgular çıkarır; Critic'ten sonra ek arama yapar | `OLLAMA_MODEL` |
| Analyst | Ortak temaları, çelişkileri ve sınırlılıkları belirler | `OLLAMA_MODEL` |
| Writer | Raporu yazar, gerekirse kısaltır ve Critic'e göre düzeltir | `WRITER_MODEL` |
| Critic | Raporu kaynaklarla karşılaştırır, desteksiz iddiaları ve arama sorgularını listeler | `CRITIC_MODEL` |

## Proje bileşenleri

| Bileşen | Görevi | Adres |
|---|---|---|
| `app_pixel.py` | Ana uygulama: beş ajanlı akış, Critic, rapor ayarları, geçmiş | http://localhost:8501 |
| `app.py` | Sade "standart mod": Researcher → Analyst → Writer, Planner ve Critic yok. Değerlendirmede **baseline** olarak kullanılır | http://localhost:8501 |
| Pixel Office Web (opsiyonel) | Ajanların ofis arayüzü | http://localhost:5173 |
| Pixel Office API (opsiyonel) | Web arayüzü ile ajan olayları arasındaki API | http://127.0.0.1:8787 |
| Ollama | Yerel dil modelini çalıştırır | http://localhost:11434 |

Pixel Office kapalıysa araştırma yine çalışır; yalnızca ofis görselleştirmesi olmaz.

## Gereksinimler

- Windows 10/11, macOS veya Linux
- Python 3.11–3.13 (sabitlenen Streamlit sürümü 3.11 ister; CrewAI 3.14 desteklemiyor)
- Ollama
- İnternet bağlantısı (kurulum ve web araması için)
- Pixel Office için: Node.js LTS ve npm (opsiyonel)

GPU zorunlu değildir; GPU yoksa Ollama CPU'da çalışır ama yanıtlar yavaşlar.

## Kurulum

### 1. Depoları indirin

```bash
mkdir multi-agent-workspace
cd multi-agent-workspace

git clone https://github.com/Enesb06/multi-agent-research.git multi-agent-research
# Opsiyonel: ofis görselleştirmesi
git clone https://github.com/gonzalonicolasr/pixel-office.git pixel-office
```

### 2. Ollama'yı kurun ve modeli indirin

Ollama'yı https://ollama.com adresinden kurun, sonra:

```bash
ollama pull qwen2.5:3b
ollama list
```

### 3. Python ortamını hazırlayın

Windows (PowerShell):

```powershell
cd multi-agent-workspace\multi-agent-research
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

PowerShell sanal ortamı etkinleştirmeye izin vermezse: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

macOS / Linux:

```bash
cd multi-agent-workspace/multi-agent-research
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Sayfa okumanın çalıştığını kontrol edin:

```bash
python -m src.search
```

`trafilatura yüklü: True` ve en az bir satırda `ok` görmelisiniz.

### 4. (Önerilen) Tavily arama anahtarını ekleyin

Web araması varsayılan olarak DuckDuckGo ile yapılır. DuckDuckGo resmi bir API değildir ve zaman zaman sonuç döndürmez. Daha güvenilir arama için ücretsiz bir Tavily anahtarı ekleyin:

1. https://app.tavily.com adresinde ücretsiz hesap açın (kart gerekmez, ayda 1.000 arama).
2. Proje klasöründeki `.env.example` dosyasını kopyalayıp adını `.env` yapın.
3. `TAVILY_API_KEY=` satırına anahtarınızı yazın: `TAVILY_API_KEY=tvly-...`
4. Kontrol: `python -m src.search` çıktısında `Arama kaynağı: Tavily (yedek: DuckDuckGo)` ve `Tavily testi: 2 sonuç` görmelisiniz.

Anahtar varsa önce Tavily kullanılır; Tavily hata verirse ya da sonuç döndürmezse otomatik olarak DuckDuckGo'ya geçilir. Tavily sayfa metnini de döndürdüğü için botları engelleyen sitelerin tam metni de okunabilir. Dil modeli her durumda yerelde (Ollama) çalışır; Tavily'ye yalnızca arama sorgusu gider. `.env` dosyası `.gitignore`'dadır, anahtarı GitHub'a yüklemeyin.

### 5. (Opsiyonel) Pixel Office'u hazırlayın

Pixel Office'a araştırma olaylarını alan küçük bir uç nokta (`POST /api/bridge`) eklenmesi gerekir. Bir kez çalıştırın:

```bash
python patch_pixel_office.py ../pixel-office
```

Betik `server/index.ts` dosyasının yedeğini (`index.ts.bak`) alır, sonra köprüyü ekler. Ardından:

```bash
cd ../pixel-office
npm install
npm run dev
```

Pixel Office'un **Modeller** bölümünde Ollama sağlayıcısını tanımlayın:

| Alan | Değer |
|---|---|
| İsim | Ollama Local |
| Tür | OpenAI-compatible |
| Base URL | `http://localhost:11434/v1` |
| API Key | `ollama` |
| Model | `qwen2.5:3b` |

**Equipo / Ekip** bölümünde **Planner, Researcher, Analyst, Writer** adlı ajanları oluşturun. **Critic** adlı bir ajan da eklerseniz Critic adımı ofiste görünür; eklemezseniz Critic yine çalışır, yalnızca ofiste gösterilmez.

### 6. Uygulamayı başlatın

```bash
python -m streamlit run app_pixel.py
```

Tarayıcıda http://localhost:8501 adresini açın.

## Ayarlar (ortam değişkenleri)

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `OLLAMA_MODEL` | `ollama/qwen2.5:3b` | Varsayılan model |
| `WRITER_MODEL` | `OLLAMA_MODEL` | Writer'ın modeli; makine kaldırıyorsa `ollama/qwen2.5:7b` rapor kalitesini belirgin biçimde artırır |
| `CRITIC_MODEL` | `OLLAMA_MODEL` | Critic'in modeli; Writer'dan farklı bir model denetimi güçlendirir (ör. `ollama/llama3.2:3b`) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama adresi |
| `TAVILY_API_KEY` | boş | Tavily arama anahtarı; boşsa yalnızca DuckDuckGo kullanılır (`.env` dosyasına yazılabilir) |
| `MAX_SEARCH_RESULTS` | `6` | En fazla web kaynağı |
| `FETCH_PAGES` | `3` | Tam metni okunacak kaynak sayısı (0 = yalnızca arama özetleri) |
| `FOLLOWUP_QUERIES` | `2` | Critic → Researcher döngüsündeki en fazla ek sorgu (0 = döngü kapalı) |
| `FOLLOWUP_RESULTS` | `2` | Ek sorgu başına kaynak |

Örnek (PowerShell): `$env:CRITIC_MODEL="ollama/llama3.2:3b"; python -m streamlit run app_pixel.py`
Örnek (bash): `CRITIC_MODEL=ollama/llama3.2:3b python -m streamlit run app_pixel.py`

## Doğrulama nasıl çalışıyor?

Writer raporu yazdıktan sonra:

1. **Atıf kontrolü (kod):** Model atıfları `(1)`, `(2, 5)` ya da `(Source 3)` gibi yazdıysa `(Kaynak [n])` biçimine çevrilir. Var olmayan kaynak numaraları (`[7]`, 6 kaynak varken) bulunur ve silinir.
2. **Sayı kontrolü (kod):** Rapordaki her yüzde, sayı ve yıl, cümlenin atıf yaptığı kaynağın metninde aranır. Örnek: kaynak "çalışanların beşte biri" derken rapor "%50'sinden fazlası" yazarsa bu cümle sorun olarak işaretlenir.
3. **Critic (LLM):** Raporu kaynaklarla karşılaştırır, en fazla 5 sorun ve her biri için bir arama sorgusu yazar.
4. **Bulgu süzme (kod):** Critic'in alıntıladığı cümle raporda yoksa ya da cümle atıf yaptığı kaynakla neredeyse aynıysa bulgu yanlış alarm olarak elenir ve arayüzde gösterilir.
5. **Geri besleme döngüsü:** Researcher, Critic'in sorgularıyla yeni kaynak arar; bulduklarını Writer'a ek kanıt olarak verir.
6. **Revizyon (LLM) ve doğrulama (kod):** Writer raporu düzeltir. Revizyon taslağın uzunluğunun 1,5 katını aşarsa önce taslak uzunluğuna kısaltılır. Bölüm başlıklarını ve uzunluğu yine korumazsa reddedilir. İşaretlenen cümleler hâlâ duruyorsa "düzeltilemedi" olarak gösterilir; kaynakta geçmeyen sayı içeren cümleler kodla silinir.

## Testler

```bash
python -m pytest
```

Testler Ollama ya da internet gerektirmez. `tests/test_pipeline.py`, sahte bir LLM ve sahte arama ile tüm akışı uçtan uca çalıştırır. `tests/test_review.py`, kayıtlı gerçek bir çalıştırmayı (`tests/fixtures/critic_missed_number.json`) kullanır: o çalıştırmada Critic "%50 ile beşte bir" hatasını kaçırmıştı.

## Değerlendirme

`eval/run_eval.py`, aynı konuları (`eval/topics.txt`, 4 Türkçe + 4 İngilizce) farklı yapılandırmalarla çalıştırıp ölçer.

```bash
# 1) Çalıştır (Ollama açıkken; 8 konu x 3 yapılandırma, makineye göre 30-90 dk)
python -m eval.run_eval run

# 2) eval/results/<zaman>/claims_to_label.csv dosyasını açın ve "supported" sütununu
#    yes / partial / no ile doldurun (iddia, atıf yaptığı kaynak metniyle destekleniyor mu?)

# 3) Özet tablo
python -m eval.run_eval summarize eval/results/<zaman>
```

Yapılandırmalar: `baseline` (standart mod), `no_critic`, `critic`, `critic_noloop`. Başka bir modeli denemek için `OLLAMA_MODEL` ortam değişkenini değiştirip `--tag qwen7b` gibi bir etiketle ayrı çalıştırın; `summarize` birden fazla sonuç klasörünü birlikte tabloya döker.

Ölçümler: süre, kelime sayısı, tam metni okunan kaynak, geçersiz atıf, kaynakta geçmeyen sayı (taslak ve son rapor), Critic bulguları (elenen, düzeltilemeyen, kodla silinen) ve elle etiketlenen iddiaların desteklenme oranı.

### Sonuçlar

> Değerlendirme çalıştırıldıktan sonra `summary.md` tablosunu buraya ekleyin.

## Sınırlılıklar

- **Model kapasitesi:** 3B model özellikle "Analiz" bölümünde tekrar eden, zayıf cümleler üretebilir. Daha büyük bir Writer modeli (`WRITER_MODEL`) bunu azaltır.
- **Kaynak kalitesi:** Arama sonuçlarının bir kısmı PDF ya da botları engelleyen sitelerdir (ResearchGate, Scribd); bunların tam metni okunamaz ve yalnızca arama özeti kullanılır. Arayüz her kaynağın tam metninin okunup okunmadığını gösterir.
- **Doğrulama sınırları:** Sayı kontrolü yazıyla yazılmış oranları (ör. "beşte bir" ile "%20") eşleştirmez; bu durumda doğru bir cümle de işaretlenebilir. Yanlış alarm elemesi kelime örtüşmesine dayanır; anlamca farklı ama aynı kelimeleri kullanan bir cümleyi kaçırabilir.
- **Prompt injection:** Web metni prompta girer. Kaynaklar `<source>` etiketleriyle ayrılır ve modellere içlerindeki talimatlara uymamaları söylenir; bu önlem riski azaltır ama tamamen ortadan kaldırmaz.
- **Arama:** Tavily anahtarı yoksa arama DuckDuckGo tabanlı `ddgs` kütüphanesiyle yapılır; bu resmi bir API değildir ve engellenebilir. Reklam ve yönlendirme bağlantıları (ör. `bing.com/aclick`) ile tam adresi olmayan sonuçlar kaynak olarak kullanılmaz, çünkü okuyucu bu kaynakları doğrulayamaz. Hiç sonuç yoksa uydurma kaynak üretmemek için araştırma durdurulur.

## Proje yapısı

```text
app_pixel.py            Ana Streamlit uygulaması
app.py                  Standart mod (baseline)
patch_pixel_office.py   Pixel Office'a köprü uç noktasını ekler
src/
  agents.py             Ajan tanımları (rol, hedef, model)
  tasks.py              Görev promptları ve rapor seçenekleri
  crew.py               Orkestrasyon, Critic ve geri besleme döngüsü
  review.py             LLM'siz kontroller: atıf, sayı, bulgu süzme, revizyon doğrulama
  search.py             Web araması, sayfa okuma, kaynak biçimlendirme
  pixel_bridge.py       Pixel Office olay köprüsü
  history.py            Araştırma geçmişi (outputs/history)
  pdf_report.py         PDF çıktısı
  ui.py, atmosphere.py  Arayüz bileşenleri ve tema
eval/                   Değerlendirme betiği ve konular
tests/                  Birim ve uçtan uca testler
```

## Sık karşılaşılan sorunlar

**Model bulunamadı:** `ollama list` ile kontrol edin, gerekirse `ollama pull qwen2.5:3b`.

**Ollama bağlantısı kurulamıyor:** Ollama'nın çalıştığını kontrol edin: `curl http://localhost:11434/v1/models` (PowerShell: `Invoke-RestMethod http://localhost:11434/v1/models`).

**Hiçbir kaynağın tam metni okunmuyor:** `python -m src.search <url>` ile teşhis edin. Çıktıdaki durum kodları: `trafilatura_missing` (paket kurulu değil), `skipped_domain` / `skipped_file` (bilerek atlanan site veya PDF), `download_failed` (site erişimi engelledi veya zaman aşımı), `too_short` (sayfada yeterli metin yok).

**Python modülü bulunamadı:** Sanal ortamı etkinleştirip `pip install -r requirements.txt` komutunu tekrar çalıştırın.

**Uygulama yavaş:** Daha küçük bir model deneyin ya da `FOLLOWUP_QUERIES=0` ile geri besleme döngüsünü kapatın.

## Ekip

| Kişi | Sorumluluk | Dosyalar |
|---|---|---|
| Enes Burak Karakaş | Ajan akışı ve Critic → Researcher döngüsü, ana uygulama, ayarlar, Pixel Office köprüsü | `src/crew.py`, `app_pixel.py`, `src/config.py`, `src/pixel_bridge.py`, `patch_pixel_office.py` |
| Esra Can Ünal | Ajanlar ve promptlar (Planner, Researcher, Analyst, Writer, Critic rolleri ve görev talimatları), arayüz tasarımı | `src/agents.py`, `src/tasks.py`, `src/ui.py`, `src/atmosphere.py` |
| Emir Özuyanık | Web araması ve kaynaklar (Tavily, DuckDuckGo, sayfa okuma), değerlendirme betiği, PDF çıktısı, geçmiş, standart mod | `src/search.py`, `eval/`, `src/pdf_report.py`, `src/history.py`, `app.py` |
| Cerenay Kocata | Critic doğrulaması: atıf ve sayı kontrolleri, yanlış alarm eleme, revizyon doğrulama; birim ve uçtan uca testler | `src/review.py`, `tests/` |

SENG 481 – Introduction to Generative AI, final projesi.

## Lisans

Ana proje ve Pixel Office bağımlılığının lisans koşullarını kendi depolarındaki lisans dosyalarından kontrol edin.
