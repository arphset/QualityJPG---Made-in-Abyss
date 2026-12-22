import os
import httpx

API = os.environ.get("ML_URL", "http://ml:8080")
LLM_ERROR_PREFIX = "⚠️ Ошибка связи с Ollama"


def analyze_image(content):
    response = httpx.post(API + "/analysis", content=content, timeout=28, trust_env=False)
    response.raise_for_status()
    return response.json()


def stream_recommendations(result):
    try:
        with httpx.stream("POST", API + "/advice", json=result, timeout=65, trust_env=False) as response:
            response.raise_for_status()
            yield from response.iter_text()
    except httpx.HTTPError:
        yield "\n" + LLM_ERROR_PREFIX + ". Сервис рекомендаций недоступен. Повторите проверку позже."
