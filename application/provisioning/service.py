"""
مسئولیت: هماهنگ‌سازی Provisioning خودرو با اعتبارسنجی پیش از اجرا.

تمام تنظیمات و منابع موردنیاز پیش از ایجاد Host بررسی می‌شوند.
در صورت شکست Preflight هیچ عملیات تغییردهنده‌ای اجرا نخواهد شد.
در شکست مراحل پس از ساخت Host، منابع ایجادشده فقط پس از تأیید مالکیت Host به‌صورت امن Rollback می‌شوند.
"""

from application.provisioning.models import ProvisioningResult
from application.provisioning.tracker import ProvisioningTracker
from application.provisioning.vehicle_service import VehicleService
from application.provisioning.equipment_service import EquipmentService
from application.provisioning.health_items import HealthItemService
from application.provisioning.triggers import TriggerService


class VehicleProvisioningService:
    def __init__(
        self,
        vehicle_service=None,
        equipment_service=None,
        trigger_service=None,
        health_item_service=None,
    ):
        self.vehicle_service = vehicle_service or VehicleService()
        self.equipment_service = equipment_service
        self.trigger_service = trigger_service or TriggerService()
        self.health_item_service = health_item_service or HealthItemService()

    def _preflight(self, vehicle):
        required_services = (
            ("VehicleService", self.vehicle_service, "validate_host_configuration"),
            ("EquipmentService", self.equipment_service, "validate_configuration"),
            ("TriggerService", self.trigger_service, "validate"),
            ("HealthItemService", self.health_item_service, "validate"),
        )

        for service_name, service, method_name in required_services:
            method = getattr(service, method_name, None) if service else None
            if not callable(method):
                raise RuntimeError(
                    "%s is not configured correctly for provisioning."
                    % service_name
                )

        self.vehicle_service.validate_host_configuration()
        # Check router, NVR and all camera IPs before provisioning writes.
        self.vehicle_service.validate_vehicle_network(vehicle)
        self.equipment_service.validate_configuration()
        self.trigger_service.validate(vehicle)

        self.health_item_service.validate()
        return {"validated": True}

    def provision_vehicle(self, vehicle_id):
        result = ProvisioningResult(vehicle_id=str(vehicle_id))
        stage = "vehicle_configuration"

        try:
            vehicle = self.vehicle_service.build_vehicle_config(vehicle_id)
            result.complete_stage(stage, vehicle)

            stage = "preflight"
            preflight_result = self._preflight(vehicle)
            result.complete_stage(stage, preflight_result)

            import uuid
            run_id = str(uuid.uuid4())
            tracker = ProvisioningTracker()

            stage = "host"
            host_id = self.vehicle_service.ensure_host(vehicle, run_id)
            result.host_id = str(host_id)
            result.complete_stage(stage, {"host_id": str(host_id)})

            stage = "equipment"
            equipment_result = self.equipment_service.configure(
                host_id, vehicle, tracker=tracker
            )
            result.complete_stage(stage, equipment_result)

            stage = "triggers"
            trigger_result = self.trigger_service.configure(
                host_id, vehicle, tracker=tracker
            )
            result.complete_stage(stage, trigger_result)

            stage = "health_items"
            health_result = self.health_item_service.configure(
                host_id, tracker=tracker
            )
            result.complete_stage(stage, health_result)

            stage = "finalize"
            finalize_result = self.vehicle_service.finalize_host(
                vehicle, host_id, run_id
            )
            result.complete_stage(stage, finalize_result)

            result.success = True
            return result

        except Exception as error:
            result.fail(stage, error)
            if (
                "tracker" in locals()
                and "vehicle" in locals()
                and "run_id" in locals()
                and result.host_id is not None
            ):
                self._rollback_created_resources(
                    result, vehicle, result.host_id, run_id, tracker
                )
            return result


    def _rollback_created_resources(self, result, vehicle, host_id, run_id, tracker):
        resources = tracker.created_resources()
        if not resources:
            if tracker.requires_manual_review:
                result.stages["rollback"] = {
                    "status": "manual_review",
                    "deleted": [],
                    "errors": [],
                    "manual_reviews": list(tracker.manual_reviews),
                }
            return

        deleted = []
        errors = []

        try:
            verification = self.vehicle_service.verify_staged_host_for_rollback(
                vehicle, host_id, run_id
            )
            if not isinstance(verification, dict) or not verification.get("verified"):
                raise RuntimeError("Staged Host verification did not confirm ownership.")
        except Exception as verification_error:
            reason = (
                "Rollback refused because staged Host verification failed: %s"
                % verification_error
            )
            tracker.mark_manual_review(reason)
            result.stages["rollback"] = {
                "status": "manual_review",
                "deleted": [],
                "errors": [],
                "manual_reviews": list(tracker.manual_reviews),
            }
            return

        equipment_repository = getattr(self.equipment_service, "item_repository", None)
        host_repository = getattr(self.equipment_service, "host_repository", None)
        trigger_repository = getattr(self.trigger_service, "repository", None)

        handlers = {
            "trigger": getattr(trigger_repository, "delete_trigger", None),
            "item": getattr(equipment_repository, "delete_item", None),
            "interface": getattr(host_repository, "delete_interface", None),
        }

        # tracker.rollback_order() is Trigger -> Item -> Interface,
        # newest resource first within each type.
        for resource in tracker.rollback_order():
            resource_type = resource.get("type")
            resource_id = resource.get("id")
            handler = handlers.get(resource_type)

            try:
                if not callable(handler):
                    raise RuntimeError(
                        "No verified delete handler for resource type %s."
                        % resource_type
                    )
                handler(resource_id)
                deleted.append({
                    "type": resource_type,
                    "id": str(resource_id),
                })
            except Exception as rollback_error:
                tracker.record_rollback_error(
                    resource_type, resource_id, rollback_error
                )
                tracker.mark_manual_review(
                    "Rollback failed for %s %s: %s"
                    % (resource_type, resource_id, rollback_error),
                    resource_type=resource_type,
                    resource_id=resource_id,
                )
                errors.append({
                    "type": resource_type,
                    "id": str(resource_id),
                    "error": str(rollback_error),
                })

        result.stages["rollback"] = {
            "status": (
                "manual_review"
                if errors or tracker.requires_manual_review
                else "completed"
            ),
            "deleted": deleted,
            "errors": errors,
            "manual_reviews": list(tracker.manual_reviews),
        }

    def provision_many(self, vehicle_ids):
        return [
            self.provision_vehicle(vehicle_id)
            for vehicle_id in vehicle_ids
        ]
