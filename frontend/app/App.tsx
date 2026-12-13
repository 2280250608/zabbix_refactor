import { useCallback, useEffect, useState } from 'react';
import { apiClient } from './runtime-adapter';
import type { FleetResponse } from '../shared/types/fleet';
import { VehicleDetailsProvider } from '../features/fleet/components/VehicleDetails';
import { Icon } from '../shared/components/Icon';
 import { VehiclesPage } from '../features/vehicles/pages/VehiclesPage';
import { VehicleReportPage } from '../features/vehicles/pages/VehicleReportPage';
import { DashboardPage } from '../features/dashboard/pages/DashboardPage';
import { AlertsHistoryPage } from '../features/reports/pages/AlertsHistoryPage';
import { EquipmentHistoryPage } from '../features/reports/pages/EquipmentHistoryPage';
import { StartupReportPage } from '../features/reports/pages/StartupReportPage';

type PageId = "dashboard" | "vehicles" | "vehicle-report" | "alerts" | "equipment-history" | "startup";










export default function App() {
  const [page, setPage] = useState<PageId>('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [fleet, setFleet] = useState<FleetResponse | null>(null);
  const [, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadFleet = useCallback(async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);
    setError('');

    try {
      const result = await apiClient.get('/api/fleet') as FleetResponse;

      if (!result || !result.counts || !Array.isArray(result.vehicles)) {
        throw new Error('ساختار پاسخ سرویس ناوگان معتبر نیست.');
      }

      setFleet(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'دریافت اطلاعات ناوگان ناموفق بود.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadFleet(true);
    const timer = window.setInterval(() => void loadFleet(false), 30000);
    return () => window.clearInterval(timer);
  }, [loadFleet]);


  function navigate(nextPage: PageId) {
    setPage(nextPage);
    setMobileMenuOpen(false);
  }

  return (
    <VehicleDetailsProvider client={apiClient}>
    <div className="app-shell" dir="rtl">
      {mobileMenuOpen ? (
        <button
          className="sidebar-backdrop"
          aria-label="بستن منو"
          onClick={() => setMobileMenuOpen(false)}
        />
      ) : null}

      <aside className={`sidebar ${mobileMenuOpen ? 'sidebar--open' : ''}`}>
        <div className="brand">
          <div className="brand__mark"><Icon name="fleet" /></div>
          <div className="brand__text">
            <span>سامانه پایش ناوگان</span>
          </div>
          <button
            className="sidebar__close"
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="بستن منو"
          >×</button>
        </div>

        <div className="sidebar__caption">منوی اصلی</div>
        <nav className="main-nav" aria-label="منوی اصلی">
          <button
            className={`nav-link ${page === 'dashboard' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('dashboard')}
          >
            <Icon name="dashboard" /><span>داشبورد ناوگان</span>
          </button>

          <div className="nav-section-label">مدیریت خودروها</div>
          <button
            className={`nav-link ${page === 'vehicles' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('vehicles')}
          >
            <Icon name="vehicles" /><span>فهرست خودروها</span>
          </button>
          <button
            className={`nav-link ${page === 'vehicle-report' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('vehicle-report')}
          >
            <Icon name="history" /><span>گزارش خودروها</span>
          </button>

          <div className="nav-section-label">گزارش‌ها</div>
          <button
            className={`nav-link ${page === 'alerts' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('alerts')}
          >
            <Icon name="alerts" /><span>تاریخچه هشدارها</span>
          </button>
          <button
            className={`nav-link ${page === 'equipment-history' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('equipment-history')}
          >
            <Icon name="history" /><span>تاریخچه تجهیزات</span>
          </button>
          <button
            className={`nav-link ${page === 'startup' ? 'nav-link--active' : ''}`}
            onClick={() => navigate('startup')}
          >
            <Icon name="startup" /><span>گزارش راه‌اندازی</span>
          </button>
        </nav>

        <div className="sidebar__bottom">
          <div className="connection-card">
            <span className={`connection-dot ${error ? 'connection-dot--offline' : fleet ? 'connection-dot--online' : ''}`} />
            <div>
              <strong>ارتباط با سرور</strong>
              <span>{error ? 'خطا در دریافت اطلاعات' : fleet ? 'سرویس در دسترس' : 'در حال بررسی...'}</span>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <div className="page-content" key={page}>
          {page === 'dashboard' ? (
            <DashboardPage
              fleet={fleet}
              client={apiClient}
              refreshing={refreshing}
              onRefresh={() => void loadFleet(false)}
              onMenuClick={() => setMobileMenuOpen((open) => !open)}
            />
          ) : page === 'vehicles' ? (
            <VehiclesPage client={apiClient} onMenuClick={() => setMobileMenuOpen((open) => !open)} />
          ) : page === 'vehicle-report' ? (
            <VehicleReportPage client={apiClient} onMenuClick={() => setMobileMenuOpen((open) => !open)} />
          ) : page === 'alerts' ? (
            <AlertsHistoryPage client={apiClient} onMenuClick={() => setMobileMenuOpen((open) => !open)} />
          ) : page === 'equipment-history' ? (
            <EquipmentHistoryPage client={apiClient} onMenuClick={() => setMobileMenuOpen((open) => !open)} />
          ) : (
            <StartupReportPage client={apiClient} onMenuClick={() => setMobileMenuOpen((open) => !open)} />
          )}
        </div>

        <footer className="app-footer">
          <span>داده‌ها از سامانه مانیتورینگ Zabbix دریافت می‌شوند</span>
        </footer>
      </main>
    </div>
    </VehicleDetailsProvider>
  );
}
