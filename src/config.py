"""Central configuration for the Multi-Agent Research Assistant."""

import os
from pathlib import Path
from crewai import LLM

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL","ollama/qwen2.5:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.3"))

# Ajan bazında model seçimi. Boş bırakılırsa OLLAMA_MODEL kullanılır.
# Critic'in Writer ile aynı modeli kullanması denetimin değerini düşürür; makine
# kaldırıyorsa farklı bir model verin (ör. CRITIC_MODEL=ollama/llama3.2:3b veya ollama/qwen2.5:7b).
WRITER_MODEL = os.getenv("WRITER_MODEL") or OLLAMA_MODEL
CRITIC_MODEL = os.getenv("CRITIC_MODEL") or OLLAMA_MODEL

# Critic -> Researcher geri besleme döngüsü: Critic'in önerdiği en fazla N sorgu ile ek arama.
FOLLOWUP_QUERIES = int(os.getenv("FOLLOWUP_QUERIES", "2"))      # 0 = döngü kapalı
FOLLOWUP_RESULTS = int(os.getenv("FOLLOWUP_RESULTS", "2"))      # sorgu başına ek kaynak

MAX_SEARCH_RESULTS = int(os.getenv("MAX_SEARCH_RESULTS", "6"))

# Sayfa içeriği çekme (trafilatura): ilk N sonucun gövde metni okunur.
FETCH_PAGES = int(os.getenv("FETCH_PAGES", "3"))            # 0 = kapalı, sadece arama özetleri
FETCH_TIMEOUT = int(os.getenv("FETCH_TIMEOUT", "8"))        # sayfa başına saniye
PAGE_EXCERPT_CHARS = int(os.getenv("PAGE_EXCERPT_CHARS", "1800"))  # kaynak başına LLM'e giden maks. karakter

# Critic ajanı kaynakları kısa görür (bağlam penceresi taşmasın)
CRITIC_SOURCE_CHARS = int(os.getenv("CRITIC_SOURCE_CHARS", "700"))

PIXEL_OFFICE_API_URL = os.getenv("PIXEL_OFFICE_API_URL", "http://127.0.0.1:8787")
PIXEL_OFFICE_WEB_URL = os.getenv("PIXEL_OFFICE_WEB_URL", "http://localhost:5173")

OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def get_llm(
    model: str = OLLAMA_MODEL,
    base_url: str = OLLAMA_BASE_URL,
    temperature: float = LLM_TEMPERATURE,
) -> LLM:
    """Create and return a configured CrewAI LLM instance."""
    return LLM(model=model, base_url=base_url, temperature=temperature)