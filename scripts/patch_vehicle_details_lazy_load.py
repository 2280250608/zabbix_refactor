from pathlib import Path
from datetime import datetime
import shutil

root = Path(__file__).resolve().parent.parent
vehicle_file = root / "frontend/shared/components/VehicleDetails.tsx"
app_file = root / "frontend/app/App.tsx"

vehicle = vehicle_file.read_text()
app = app_file.read_text()

checks = [
    "openVehicleDetails: (vehicle: Vehicle) => void;",
    "const [selected, setSelected] = useState<Vehicle | null>(null);",
    "const health = selected?.health;",
    "const equipment = selected?.equipment || {};",
]
if not all(x in vehicle for x in checks):
    raise SystemExit("ABORT: VehicleDetails.tsx structure differs.")
if "const [loading, setLoading] = useState(true);" not in app:
    raise SystemExit("ABORT: App.tsx loading state not found.")
if "requestSequence" in vehicle:
    raise SystemExit("ABORT: patch already appears to be applied.")

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
for path in (vehicle_file, app_file):
    backup = path.with_name(path.name + ".bak-vehicle-details-" + stamp)
    shutil.copy2(path, backup)
    print("BACKUP:", backup)

vehicle = vehicle.replace(
    "createContext, useCallback, useContext, useEffect,\n  useMemo, useState, type ReactNode,",
    "createContext, useCallback, useContext, useEffect,\n  useMemo, useRef, useState, type ReactNode,"
)
vehicle = vehicle.replace(
    "import type { Vehicle, EquipmentCheck, EquipmentMetric } from \"../types/fleet\";",
    "import { apiClient } from '../../app/runtime-adapter';\n"
    "import type { Vehicle, VehicleSummary, EquipmentCheck, EquipmentMetric } from \"../types/fleet\";"
)
vehicle = vehicle.replace(
    "openVehicleDetails: (vehicle: Vehicle) => void;",
    "openVehicleDetails: (vehicle: VehicleSummary) => void;"
)

old_state = """  const [selected, setSelected] = useState<Vehicle | null>(null);

  const close = useCallback(() => {
    setSelected(null);
  }, []);

  const openVehicleDetails = useCallback((vehicle: Vehicle) => {
    setSelected(vehicle);
  }, []);"""

new_state = """  const [selected, setSelected] = useState<VehicleSummary | null>(null);
  const [details, setDetails] = useState<Vehicle | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState('');
  const requestSequence = useRef(0);

  const close = useCallback(() => {
    requestSequence.current += 1;
    setSelected(null);
    setDetails(null);
    setLoading(false);
    setLoadError('');
  }, []);

  const openVehicleDetails = useCallback((vehicle: VehicleSummary) => {
    const requestId = ++requestSequence.current;
    setSelected(vehicle);
    setDetails(null);
    setLoading(true);
    setLoadError('');

    void apiClient.get('/api/vehicle', { id: vehicle.vehicle_id })
      .then((payload: unknown) => {
        if (requestId !== requestSequence.current) return;

        if (
          !payload ||
          typeof payload !== 'object' ||
          !('vehicle_id' in payload) ||
          !('equipment' in payload) ||
          String((payload as { vehicle_id: unknown }).vehicle_id) !== vehicle.vehicle_id
        ) {
          throw new Error('پاسخ جزئیات خودرو معتبر نیست.');
        }

        setDetails(payload as Vehicle);
      })
      .catch((error: unknown) => {
        if (requestId !== requestSequence.current) return;
        setLoadError(
          error instanceof Error ? error.message : 'دریافت جزئیات خودرو ناموفق بود.'
        );
      })
      .finally(() => {
        if (requestId === requestSequence.current) setLoading(false);
      });
  }, []);"""

if old_state not in vehicle:
    raise SystemExit("ABORT: modal state block not found.")

vehicle = vehicle.replace(old_state, new_state)
vehicle = vehicle.replace(
    "const health = selected?.health;\n"
    "  const healthStatus = statusClass(health?.status);\n"
    "  const equipment = selected?.equipment || {};",
    "const health = details?.health || selected?.health;\n"
    "  const healthStatus = statusClass(health?.status);\n"
    "  const equipment = details?.equipment || {};"
)

old_body = """            <div className="vehicle-modal-body">
              <div className={`health-notice ${noticeClass}`}>
                {noticeText}
              </div>
              <EquipmentGrid equipment={equipment} />
            </div>"""

new_body = """            <div className="vehicle-modal-body">
              {loading ? (
                <div className="vehicle-detail-loading" role="status">
                  در حال دریافت جزئیات و وضعیت تجهیزات خودرو...
                </div>
              ) : loadError ? (
                <div className="vehicle-detail-error" role="alert">
                  <p>دریافت جزئیات خودرو با خطا مواجه شد.</p>
                  <p>{loadError}</p>
                  <button
                    type="button"
                    onClick={() => selected && openVehicleDetails(selected)}
                  >
                    تلاش مجدد
                  </button>
                </div>
              ) : details ? (
                <>
                  <div className={`health-notice ${noticeClass}`}>
                    {noticeText}
                  </div>
                  <EquipmentGrid equipment={equipment} />
                </>
              ) : null}
            </div>"""

if old_body not in vehicle:
    raise SystemExit("ABORT: modal body block not found.")

vehicle = vehicle.replace(old_body, new_body)
app = app.replace(
    "const [loading, setLoading] = useState(true);",
    "const [, setLoading] = useState(true);"
)

vehicle_file.write_text(vehicle)
app_file.write_text(app)

print("PASS: lazy detail loading added to shared modal.")
print("PASS: loading, error, retry and stale-response protection added.")
print("PASS: unused App loading variable corrected.")
