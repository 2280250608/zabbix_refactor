"""
مسئولیت: مدیریت وضعیت پایدار هشدارهای Reboot و Overnight ناوگان.
وظایف:
- خواندن وضعیت کلی و وضعیت یک خودرو
- ذخیره و به‌روزرسانی اتمیک رکورد خودروها
- حفظ فیلدهای ناشناخته در سطح فایل و رکورد خودرو
وابستگی‌ها: JSONStore موجود در لایه Persistence.
محدودیت:
- مسیر فایل باید توسط فراخواننده تعیین شود.
- این Repository به Zabbix یا فایل‌های پروژه قدیمی دسترسی ندارد.
- تشخیص هشدار و ارسال اعلان خارج از مسئولیت این کلاس است.
"""

import copy

from infrastructure.persistence.json_store import JSONStore, PersistenceError


class RebootAlertStateRepository:
    def __init__(self, path=None, store=None):
        if store is None and path is None:
            raise ValueError("A persistence path or JSONStore is required.")

        self.store = store or JSONStore(path)

    @staticmethod
    def _validate_state(state):
        if not isinstance(state, dict):
            raise PersistenceError("Reboot alert state must be a JSON object.")

        vehicles = state.get("vehicles", {})
        if not isinstance(vehicles, dict):
            raise PersistenceError("Reboot alert vehicles must be a JSON object.")

        return state

    @staticmethod
    def _validate_vehicle_id(vehicle_id):
        value = str(vehicle_id).strip()
        if not value.isdigit():
            raise ValueError("Vehicle ID must be numeric.")
        return value

    def get_all(self):
        state = self.store.read(default={"vehicles": {}})
        self._validate_state(state)
        return copy.deepcopy(state)

    def get_vehicle(self, vehicle_id):
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        state = self.get_all()
        record = state.get("vehicles", {}).get(vehicle_id)
        return copy.deepcopy(record) if record is not None else None

    def save_vehicle(self, vehicle_id, record):
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        if not isinstance(record, dict):
            raise TypeError("Vehicle state record must be a dictionary.")

        def updater(state):
            state = {"vehicles": {}} if state is None else state
            self._validate_state(state)
            state.setdefault("vehicles", {})[vehicle_id] = copy.deepcopy(record)
            return state

        self.store.update(updater, default={"vehicles": {}})
        return self.get_vehicle(vehicle_id)

    def update_vehicle(self, vehicle_id, updater):
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        if not callable(updater):
            raise TypeError("Vehicle updater must be callable.")

        updated_record = {}

        def update_state(state):
            nonlocal updated_record

            state = {"vehicles": {}} if state is None else state
            self._validate_state(state)

            vehicles = state.setdefault("vehicles", {})
            current = vehicles.get(vehicle_id, {})
            if not isinstance(current, dict):
                raise PersistenceError("Vehicle state record must be a JSON object.")

            result = updater(copy.deepcopy(current))
            if not isinstance(result, dict):
                raise TypeError("Vehicle updater must return a dictionary.")

            vehicles[vehicle_id] = copy.deepcopy(result)
            updated_record = copy.deepcopy(result)
            return state

        self.store.update(update_state, default={"vehicles": {}})
        return updated_record
