import { useState } from 'react';
import type { Vehicle } from '../../../shared/types/fleet';
import { useVehicleDetails } from '../../fleet/components/VehicleDetails';
import { FleetStatusBadge } from '../../fleet/components/FleetStatusBadge';
import { statusLabel } from '../../../shared/utils/status';

const EQUIPMENT_LABELS = [
  { key: 'router', label: 'روتر', icon: '◈' },
  { key: 'nvr', label: 'دستگاه ضبط', icon: '▣' },
  { key: 'cameras', label: 'دوربین‌ها', icon: '◎' },
  { key: 'wifi', label: 'وای‌فای', icon: '⌁' },
] as const;

export function VehicleCard({ vehicle }: { vehicle: Vehicle }) {
  const [expanded, setExpanded] = useState(false);
  const { openVehicleDetails } = useVehicleDetails();

  return (
    <article className="vehicle-card">
      <div className="vehicle-card__top">
        <div className="vehicle-card__identity">
          <div className="vehicle-card__avatar">▣</div>
          <div>
            <h3>{vehicle.name}</h3>
            <span className="vehicle-card__id" dir="ltr">ID: {vehicle.vehicle_id}</span>
          </div>
        </div>
        <div className="vehicle-card__actions">
          <FleetStatusBadge status={vehicle.health.status} />
          <button type="button" className="vehicle-card__open"
            onClick={() => openVehicleDetails(vehicle)}>
            جزئیات کامل
          </button>
        </div>
      </div>

      <div className="vehicle-card__equipment">
        {EQUIPMENT_LABELS.map(({ key, label, icon }) => {
          const equipment = vehicle.equipment[key];
          return (
            <div className="equipment-item" key={key}>
              <span className="equipment-item__icon">{icon}</span>
              <span className="equipment-item__name">{label}</span>
              <span className={`equipment-item__state equipment-item__state--${equipment?.status || 'unknown'}`}>
                {statusLabel(equipment?.status)}
              </span>
            </div>
          );
        })}
      </div>

      <div className="vehicle-card__stats">
        <span><b>{vehicle.problems_count}</b> مشکل</span>
        <span><b>{vehicle.unknowns_count}</b> بدون داده</span>
        <span><b>{vehicle.disconnected_count}</b> قطع ارتباط</span>
      </div>

      {(vehicle.health.problems?.length || vehicle.health.unknowns?.length) ? (
        <div className="vehicle-card__details">
          <button
            type="button"
            className="details-toggle"
            aria-expanded={expanded}
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? 'بستن جزئیات' : 'مشاهده جزئیات وضعیت'}
            <span>{expanded ? '⌃' : '⌄'}</span>
          </button>

          {expanded ? (
            <div className="details-content">
              {vehicle.health.problems?.map((problem, index) => (
                <div className="detail-line detail-line--problem" key={`p-${index}`}>
                  <span>!</span>{problem.description}
                </div>
              ))}
              {vehicle.health.unknowns?.map((item, index) => (
                <div className="detail-line detail-line--unknown" key={`u-${index}`}>
                  <span>?</span>{item}
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
