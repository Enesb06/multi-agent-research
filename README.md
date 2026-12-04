# Multi-Agent Research Assistant + Pixel Office

Yerel bir büyük dil modeli (LLM) kullanarak araştırma yapan çok ajanlı (multi-agent) bir asistan. Planner, Researcher, Analyst ve Writer ajanları araştırma sürecini adım adım yürütür. Pixel Office arayüzü üzerinden ajanların ofisteki çalışmalarını takip edebilirsiniz.

## Özellikler

- Araştırma konusu girerek çok ajanlı araştırma başlatma
- Planner, Researcher, Analyst ve Writer rollerinden oluşan ekip
- Ollama üzerinden yerel LLM kullanımı
- Araştırma bulgularını analiz etme ve rapor oluşturma
- Araştırma çıktılarında kaynakları gösterme
- Pixel Office arayüzünde ajanların çalışma durumunu izleme
- Rapor çıktısı oluşturma

## Proje bileşenleri

Proje iki ayrı uygulama olarak çalışır:

| Bileşen | Görevi | Adres |
|---|---|---|
| Multi-Agent Research Assistant | Araştırmayı başlatır ve ajanları çalıştırır | http://localhost:8501 |
| Pixel Office Web | Ajanların ofis arayüzünü gösterir | http://localhost:5173 |
| Pixel Office API | Web arayüzü ile ajan/ofis verileri arasındaki API | http://127.0.0.1:8787 |
| Ollama | Yerel dil modelini çalıştırır | http://localhost:11434 |

> Not: Araştırma modeli bilgisayarınızda yerel olarak çalışır. Web araması/kaynak toplama özelliği internet bağlantısı gerektirebilir.

## Gereksinimler

- Windows 10 veya Windows 11
- Python 3.10 veya üzeri
- Node.js LTS ve npm
- Ollama
- İnternet bağlantısı (kurulum ve web üzerinden kaynak arama için)

Modeli GPU ile çalıştırmak zorunlu değildir. Uygun GPU yoksa Ollama CPU üzerinde de çalışabilir; ancak yanıtlar daha yavaş gelebilir.

## Kurulum

### 1. Depoları bilgisayarınıza alın

Önce ana proje deposunu ve Pixel Office deposunu aynı çalışma klasörünün içine indirin.

Ana proje deposu için aşağıdaki komutta `<ANA_PROJE_REPO_URL>` bölümünü GitHub depo adresinizle değiştirin:

```powershell
mkdir multi-agent-workspace
cd multi-agent-workspace

git clone <ANA_PROJE_REPO_URL> multi-agent-research
git clone https://github.com/gonzalonicolasr/pixel-office.git pixel-office
```

Klasör yapısı şu şekilde olmalıdır:

```text
multi-agent-workspace/
├── multi-agent-research/
│   ├── app_pixel.py
│   ├── requirements.txt
│   └── ...
└── pixel-office/
    ├── package.json
    └── ...
```

### 2. Ollama'yı kurun ve modeli indirin

Ollama'yı https://ollama.com adresinden kurun. Ardından PowerShell veya VS Code terminalinde:

```powershell
ollama pull qwen3.5:4b-q4_K_M
ollama list
```

Listede `qwen3.5:4b-q4_K_M` görünüyorsa model indirilmiştir.

Modeli değiştirmek isterseniz Pixel Office içindeki ajan ayarlarında kullandığınız model adını da değiştirmeniz gerekir. Daha düşük donanımlı bilgisayarlarda daha küçük bir model tercih edilebilir.

### 3. Pixel Office'u başlatın

Yeni bir terminal açın:

```powershell
cd multi-agent-workspace\pixel-office
npm install
npm run dev
```

Terminal açık kaldığı sürece Pixel Office servisleri çalışır:

- Web arayüzü: http://localhost:5173
- API: http://127.0.0.1:8787

### 4. Python ortamını hazırlayın

İkinci bir terminal açın:

```powershell
cd multi-agent-workspace\multi-agent-research

py -m venv venv
.\venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

PowerShell sanal ortamı etkinleştirmeye izin vermezse yalnızca o terminal oturumu için şu komutu çalıştırıp tekrar etkinleştirin:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

> `requirements.txt` dosyasının ana proje deposunda bulunması gerekir. Dosya yoksa proje geliştiricisinden güncel bağımlılık listesini alın.

### 5. Araştırma uygulamasını başlatın

Python ortamı etkin durumdayken:

```powershell
python -m streamlit run app_pixel.py
```

Uygulama açılmazsa ve sanal ortamı etkinleştirmeden çalıştırmak isterseniz:

```powershell
.\venv\Scripts\python.exe -m streamlit run app_pixel.py
```

Streamlit arayüzü genellikle şu adreste açılır:

http://localhost:8501

## Pixel Office içinde Ollama ayarları

Pixel Office'un **Modeller** bölümünde Ollama sağlayıcısını aşağıdaki gibi tanımlayın:

| Alan | Değer |
|---|---|
| İsim | Ollama Local |
| Tür | OpenAI-compatible |
| Base URL | `http://localhost:11434/v1` |
| API Key | `ollama` |
| Model | `qwen3.5:4b-q4_K_M` |

Ardından **Equipo / Ekip** bölümünde Planner, Researcher, Analyst ve Writer ajanlarının sağlayıcısını `Ollama Local`, modelini de `qwen3.5:4b-q4_K_M` olarak seçip kaydedin.

Pixel Office sürümüne göre ayar ekranındaki alan adları farklı görünebilir. Ollama'nın bilgisayarınızda çalıştığından emin olun.

## Her açılışta nasıl çalıştırılır?

Bilgisayarınızı yeniden başlattığınızda aşağıdaki adımları uygulayın:

1. Ollama'nın çalıştığından emin olun.
2. Birinci terminalde Pixel Office'u başlatın:

   ```powershell
   cd multi-agent-workspace\pixel-office
   npm run dev
   ```

3. İkinci terminalde araştırma uygulamasını başlatın:

   ```powershell
   cd multi-agent-workspace\multi-agent-research
   .\venv\Scripts\python.exe -m streamlit run app_pixel.py
   ```

4. Tarayıcıda http://localhost:8501 adresini açın. Pixel Office'u görmek için http://localhost:5173 adresini açın.

Uygulamaları kapatmak için ilgili terminal pencerelerinde `Ctrl + C` tuşlarına basın. Terminalleri kapattığınızda ilgili geliştirme sunucuları da durur.

## Sık karşılaşılan sorunlar

**Model bulunamadı**

```powershell
ollama list
ollama pull qwen3.5:4b-q4_K_M
```

Model adının Pixel Office'taki model alanıyla birebir aynı olduğundan emin olun.

**Ollama bağlantısı kurulamıyor**

Ollama'nın çalıştığını kontrol edin:

```powershell
Invoke-RestMethod http://localhost:11434/v1/models
```

**Python modülü bulunamadı**

Ana proje klasöründe sanal ortamı etkinleştirip bağımlılıkları tekrar yükleyin:

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Pixel Office açılmıyor**

Pixel Office klasöründe:

```powershell
npm install
npm run dev
```

**Uygulama yavaş çalışıyor**

Modelin CPU/GPU kullanımına ve bilgisayarın belleğine bağlı olarak yanıt süresi değişebilir. Daha küçük bir Ollama modeli kullanmayı deneyebilirsiniz.

## Katkıda bulunma

Projeyi geliştirmek veya hata bildirmek için GitHub üzerinden issue açabilir ya da pull request gönderebilirsiniz.

## Lisans

Ana proje ve Pixel Office bağımlılığının lisans koşullarını kendi depolarındaki lisans dosyalarından kontrol edin.
