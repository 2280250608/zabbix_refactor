import { useCallback, useEffect, useState } from 'react';
import { apiClient } from './runtime-adapter';
import type { FleetResponse } from '../shared/types/fleet';
import { VehicleDetailsProvider } from '../features/fleet/components/VehicleDetails';
import { Icon } from '../shared/components/Icon';
import { formatTime } from '../shared/utils/format-time';
import { VehiclesPage } from '../features/vehicles/pages/VehiclesPage';
import { VehicleReportPage } from '../features/vehicles/pages/VehicleReportPage';
import { DashboardPage } from '../features/dashboard/pages/DashboardPage';

type PageId = "dashboard" | "vehicles" | "vehicle-report" | "alerts" | "equipment-history" | "startup";


const PAGES: { id: PageId; title: string; subtitle: string }[] = [
  { id: 'dashboard', title: 'داشبورد ناوگان', subtitle: 'نمای کلی سلامت خودروها و تجهیزات متصل' },
  { id: 'vehicles', title: 'فهرست خودروها', subtitle: 'مدیریت عضویت خودروها در گروه ناوگان Zabbix' },
  { id: 'vehicle-report', title: 'گزارش خودروها', subtitle: 'گزارش سلامت خودروهای فعال ناوگان' },
  { id: 'alerts', title: 'تاریخچه هشدارها', subtitle: 'سوابق هشدارها و رخدادهای ثبت‌شده' },
  { id: 'equipment-history', title: 'تاریخچه تجهیزات', subtitle: 'گزارش وضعیت و خرابی تجهیزات در بازه زمانی' },
  { id: 'startup', title: 'گزارش راه‌اندازی', subtitle: 'سوابق راه‌اندازی مجدد خودروها' },
];









function ComingSoonPage({ page }: { page: PageId }) {
  const current = PAGES.find((item) => item.id === page)!;

  return (
    <section className="content-panel coming-soon">
      <div className="coming-soon__icon">
        {page === 'alerts' ? '◉' : page === 'startup' ? '↻' : '◷'}
      </div>
      <span className="section-kicker">MODULE</span>
      <h2>{current.title}</h2>
      <p>{current.subtitle}</p>
      <div className="coming-soon__note">
        این بخش در مرحله انتقال قابلیت‌های نسخه قبلی به کامپوننت‌های React است.
        پس از اتصال API و انتقال منطق اصلی، در همین صفحه فعال خواهد شد.
      </div>
    </section>
  );
}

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

  const activePage = PAGES.find((item) => item.id === page)!;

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
            <strong>FLEET MONITOR</strong>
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
          <div className="sidebar__version">FLEET MONITORING · 1.0</div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar__title">
            <button
              className="mobile-menu-button"
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="باز کردن منو"
            ><Icon name="menu" /></button>
            <div>
              <div className="breadcrumb">مدیریت ناوگان <span>/</span> {activePage.title}</div>
              <h1>{activePage.title}</h1>
              <p>{activePage.subtitle}</p>
            </div>
          </div>

          <div className="topbar__actions">
            <div className="server-time">
              <span className="server-time__icon">◷</span>
              <div>
                <small>آخرین بروزرسانی</small>
                <strong>{fleet ? formatTime(fleet.generated_at) : 'در انتظار داده'}</strong>
              </div>
            </div>
            {page === 'dashboard' && (
              <button
                className="button button--primary"
                onClick={() => void loadFleet(false)}
                disabled={refreshing}
              >
                <Icon name="refresh" />
                بروزرسانی
              </button>
            )}
          </div>
        </header>

        <div className="page-content" key={page}>
          {page === 'dashboard' ? (
            <DashboardPage fleet={fleet} client={apiClient} />
          ) : page === 'vehicles' ? (
            <VehiclesPage client={apiClient} />
          ) : page === 'vehicle-report' ? (
            <VehicleReportPage client={apiClient} />
          ) : (
            <ComingSoonPage page={page} />
          )}
        </div>

        <footer className="app-footer">
          <span>Fleet Monitoring Platform</span>
          <span>داده‌ها از سامانه مانیتورینگ Zabbix دریافت می‌شوند</span>
        </footer>
      </main>
    </div>
    </VehicleDetailsProvider>
  );
}
