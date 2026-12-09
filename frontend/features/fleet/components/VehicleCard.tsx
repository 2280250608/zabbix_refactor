import type { Vehicle } from '../../../shared/types/fleet';
import type { ApiClient } from '../../../shared/types/api-client';
import { FleetStatusBadge } from './FleetStatusBadge';
import { MessengerSend } from './MessengerSend';

interface VehicleCardProps {
  vehicle: Vehicle;
  onSelect: () => void;
  client?: ApiClient;
  showMessenger?: boolean;
}

export function vehicleHasNoSnmpData(vehicle: Vehicle): boolean {
  return vehicle.equipment.router?.checks?.snmp?.status !== 'healthy';
}

export function VehicleCard({
  vehicle,
  onSelect,
  client,
  showMessenger = false,
}: VehicleCardProps) {
  const noData = vehicleHasNoSnmpData(vehicle);
  const networkUnstable =
    vehicle.equipment.router?.checks?.ping?.status === 'unstable';

  return (
    <article className="attention-row">
      <button
        type="button"
        className="attention-row__details"
        onClick={onSelect}
        aria-label={`مشاهده جزئیات خودروی ${vehicle.name}`}
      >
        <div className="attention-row__identity">
          <strong>{vehicle.name || `خودرو ${vehicle.vehicle_id}`}</strong>
        </div>

        <div className="attention-row__badges">
          <FleetStatusBadge status={vehicle.health.status} />
          <span
            className={`attention-row__data-badge ${
              noData
                ? 'attention-row__data-badge--missing'
                : 'attention-row__data-badge--available'
            }`}
          >
            {noData ? 'بدون داده' : 'با داده'}
          </span>
          {networkUnstable && (
            <span className="attention-row__data-badge attention-row__data-badge--unstable">
              ارتباط شبکه ناپایدار
            </span>
          )}
        </div>
      </button>

      {showMessenger && client && (
        <MessengerSend
          client={client}
          vehicleId={vehicle.vehicle_id}
          vehicleName={vehicle.name || `خودرو ${vehicle.vehicle_id}`}
        />
      )}
    </article>
  );
}
