"""
مسئولیت: مدل خروجی عملیات Provisioning.
وظایف: نگهداری شناسه خودرو، Host و نتیجه هر مرحله.
وابستگی‌ها: dataclasses و کتابخانه استاندارد Python.
محدودیت: این مدل‌ها عملیات اجرایی یا ارتباط خارجی انجام نمی‌دهند.
"""

from dataclasses import dataclass, field


@dataclass
class ProvisioningResult:
    vehicle_id: str
    host_id: str = None
    stages: dict = field(default_factory=dict)
    success: bool = False
    error: str = None
    failed_stage: str = None

    def complete_stage(self, name, result=None):
        self.stages[name] = {
            "status": "completed",
            "result": result,
        }

    def fail(self, stage, error):
        self.failed_stage = stage
        self.error = str(error)
        self.stages[stage] = {
            "status": "failed",
            "error": str(error),
        }
