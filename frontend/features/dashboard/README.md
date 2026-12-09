# Dashboard Feature

- `pages/DashboardPage.tsx`: fleet health overview, attention list, and failure trend.
- `components/Pagination.tsx`: reusable pagination for the attention list.
- Fleet data and API client are injected by the application shell.
- Vehicle details are opened through the shared `VehicleDetailsProvider`.
- Global styling remains in `app/fleet.css`.
