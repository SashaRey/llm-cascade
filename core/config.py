import os
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Загружаем переменные из файла .env, если он есть
load_dotenv()


class AgentConfig(BaseModel):
    """Конфигурация для управления агентами и бюджетом"""

    # Бюджетные настройки
    monthly_budget_rub: float = Field(
        default=250.0, description="Месячный лимит в рублях"
    )

    # Настройки моделей
    worker_model_name: str = Field(
        default="deepseek-flash", description="Основная рабочая модель"
    )
    arbitrator_model_name: str = Field(
        default="qwen4-max", description="Модель-арбитр для сложных задач"
    )

    # Пороги принятия решений
    confidence_threshold: float = Field(
        default=0.7, description="Порог уверенности для роутера"
    )

    # API Ключи (безопаснее брать из переменных окружения)
    api_key_worker: str = Field(
        default=os.getenv("WORKER_API_KEY", ""), description="Ключ для DeepSeek"
    )
    api_key_arbitrator: str = Field(
        default=os.getenv("ARBITRATOR_API_KEY", ""), description="Ключ для Qwen"
    )

    class Config:
        env_file = ".env"


# Глобальный экземпляр конфига для удобства импорта
config = AgentConfig()
