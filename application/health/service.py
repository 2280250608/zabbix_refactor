"""
مسئولیت: سرویس کاربردی ارزیابی سلامت خودرو.
وظایف: فراهم‌کردن نقطه ورود واحد برای اجرای Health.
وابستگی‌ها: HealthEvaluator و HealthRepository.
محدودیت: ارسال داده و زمان‌بندی در این سرویس انجام نمی‌شود.
"""

from application.health.evaluator import HealthEvaluator
from infrastructure.configuration.health import load_health_config
from infrastructure.zabbix.repositories.health_repository import HealthRepository


class HealthService:
    def __init__(self, repository=None, config=None, clock=None):
        self.repository = repository or HealthRepository()
        self.config = config if config is not None else load_health_config()
        self.evaluator = HealthEvaluator(
            self.repository, self.config, clock=clock
        )

    def evaluate_vehicle(self, host_id):
        return self.evaluator.evaluate(host_id)
