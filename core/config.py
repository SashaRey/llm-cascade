import os
from dotenv import load_dotenv

load_dotenv()

# Единый base_url для всех тиров (OpenAI-совместимый API)
DEFAULT_BASE_URL = "https://gpt-gw.alexbers.com/api/v1"


class AgentConfig:
    def __init__(self):
        self.monthly_budget_rub = float(os.getenv("MONTHLY_BUDGET", 250.0))
        self.confidence_threshold = float(os.getenv("CONFIDENCE_THRESHOLD", 0.7))
        self.fx_rate_usd_rub = float(os.getenv("FX_RATE_USD_RUB", 92.0))
        self.request_timeout_s = float(os.getenv("LLM_TIMEOUT_S", 60.0))

        # Классификатор: определяет сложность запроса
        self.classifier_base_url = os.getenv("CLASSIFIER_BASE_URL", DEFAULT_BASE_URL)
        self.classifier_api_key = os.getenv("CLASSIFIER_API_KEY", "")
        self.classifier_model_name = os.getenv(
            "CLASSIFIER_MODEL", "qwen/qwen-2.5-coder-32b-instruct"
        )

        # Воркер: дешёвая модель для простых запросов
        self.worker_base_url = os.getenv("WORKER_BASE_URL", DEFAULT_BASE_URL)
        self.worker_model_name = os.getenv("WORKER_MODEL", "deepseek/deepseek-chat")
        self.api_key_worker = os.getenv("WORKER_API_KEY", "")

        # Арбитр: сильная модель для сложных запросов
        self.arbitrator_base_url = os.getenv("ARBITER_BASE_URL", DEFAULT_BASE_URL)
        self.arbitrator_model_name = os.getenv("ARBITER_MODEL", "qwen/qwen-plus")
        self.api_key_arbitrator = os.getenv("ARBITER_API_KEY", "")


config = AgentConfig()
