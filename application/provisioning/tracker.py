"""
مسئولیت: ثبت حافظه‌ای مالکیت منابع ایجادشده در یک اجرای Provisioning.
محدودیت:
- فقط منابعی ثبت می‌شوند که ایجاد آن‌ها اثبات شده باشد.
- هیچ منبعی را حذف یا با Zabbix ارتباط برقرار نمی‌کند.
- اطلاعات فقط تا پایان اجرای جاری در حافظه نگهداری می‌شوند.
"""


class ProvisioningTracker:
    RESOURCE_TYPES = ("trigger", "item", "interface")

    def __init__(self):
        self._created = []
        self._created_keys = set()
        self.manual_reviews = []
        self.rollback_errors = []

    def register_created(self, resource_type, resource_id):
        """ثبت منبعی که ایجاد آن در اجرای جاری قطعی و تأیید شده است."""
        if resource_type not in self.RESOURCE_TYPES:
            raise ValueError("Unsupported provisioning resource type.")

        if resource_id is None or not str(resource_id).strip():
            raise ValueError("Resource ID must be non-empty.")

        resource_id = str(resource_id).strip()
        key = (resource_type, resource_id)

        if key in self._created_keys:
            return False

        self._created_keys.add(key)
        self._created.append({
            "type": resource_type,
            "id": resource_id,
        })
        return True

    def created_resources(self):
        """منابع ایجادشده را بدون افشای فهرست داخلی برمی‌گرداند."""
        return [dict(resource) for resource in self._created]

    def rollback_order(self):
        """حذف به ترتیب Trigger، Item، Interface؛ معکوس در هر گروه."""
        return [
            dict(resource)
            for resource_type in ("trigger", "item", "interface")
            for resource in reversed(self._created)
            if resource["type"] == resource_type
        ]

    def mark_manual_review(self, reason, resource_type=None, resource_id=None):
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Manual review reason must be non-empty.")

        self.manual_reviews.append({
            "reason": reason.strip(),
            "type": resource_type,
            "id": (
                str(resource_id).strip()
                if resource_id is not None else None
            ),
        })

    def record_rollback_error(self, resource_type, resource_id, error):
        self.rollback_errors.append({
            "type": resource_type,
            "id": str(resource_id),
            "error": str(error),
        })

    @property
    def requires_manual_review(self):
        return bool(self.manual_reviews)
