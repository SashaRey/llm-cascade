import os
from dotenv import load_dotenv

load_dotenv()

class AgentConfig:
    def __init__(self):
        self.monthly_budget_rub = float(os.getenv("MONTHLY_BUDGET", 250.0))
        self.worker_model_name = os.getenv("WORKER_MODEL", "deepseek-flash")
        self.arbitrator_model_name = os.getenv("ARBITRATOR_MODEL", "qwen4-max")
        self.confidence_threshold = float(os.getenv("CONFIDENCE_THRESHOLD", 0.7))
        
        # Ключи (пустые строки, если не заданы)
        self.api_key_worker = os.getenv("WORKER_API_KEY", "")
        self.api_key_arbitrator = os.getenv("ARBITRATOR_API_KEY", "")

config = AgentConfig()