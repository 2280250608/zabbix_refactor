import { useCallback, useEffect, useState } from 'react';
import { PageHeader } from '../../../shared/components/PageHeader';
import type { ApiClient } from '../../../shared/types/api-client';

interface ZabbixRole {
  roleid: string | number;
  name: string;
  type: string | number;
  readonly?: boolean | number | string;
}

interface RolesResponse {
  roles: ZabbixRole[];
  can_manage_roles: boolean;
}

interface RoleManagementPageProps {
  client: ApiClient;
  onMenuClick: () => void;
}

function roleTypeLabel(type: string | number): string {
  switch (String(type)) {
    case '1': return 'کاربر';
    case '2': return 'مدیر';
    case '3': return 'مدیر ارشد';
    default: return 'نامشخص';
  }
}

function isReadOnly(value: ZabbixRole['readonly']): boolean {
  return value === true || value === 1 || value === '1';
}

export function RoleManagementPage({
  client,
  onMenuClick,
}: RoleManagementPageProps) {
  const [roles, setRoles] = useState<ZabbixRole[]>([]);
  const [canManageRoles, setCanManageRoles] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadRoles = useCallback(async (initial = false) => {
    if (initial) setLoading(true);
    else setRefreshing(true);

    setError('');

    try {
      const response = await client.get(
        '/api/management/roles'
      ) as RolesResponse;

      if (!response || !Array.isArray(response.roles)) {
        throw new Error('ساختار پاسخ فهرست نقش‌ها معتبر نیست.');
      }

      setRoles(response.roles);
      setCanManageRoles(response.can_manage_roles === true);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'دریافت فهرست نقش‌ها ناموفق بود.'
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [client]);

  useEffect(() => {
    void loadRoles(true);
  }, [loadRoles]);

  return (
    <>
      <PageHeader
        title="مدیریت نقش‌ها"
        subtitle="مشاهده نقش‌ها و سطح دسترسی تعریف‌شده در Zabbix"
        showRefresh
        refreshing={refreshing}
        disabled={loading}
        onRefresh={() => void loadRoles(false)}
        onMenuClick={onMenuClick}
      />

      <section className="content-panel role-management">
        <div className="section-heading">
          <div>
            <span className="section-kicker">USER MANAGEMENT</span>
            <h2>نقش‌های سامانه</h2>
            <p>منبع اطلاعات و تنظیمات نقش‌ها، خود Zabbix است.</p>
          </div>

          <span className="role-count">
            {roles.length} نقش
          </span>
        </div>

        {!canManageRoles && !loading && !error && (
          <div className="vehicle-management-readonly">
            دسترسی شما به مشاهده نقش‌ها محدود است. عملیات ایجاد،
            ویرایش و حذف نقش فقط با مجوز مدیر ارشد Zabbix انجام می‌شود.
          </div>
        )}

        {error && (
          <div className="health-notice danger" role="alert">
            {error}
          </div>
        )}

        {loading ? (
          <div className="empty-state">در حال دریافت نقش‌ها...</div>
        ) : error ? (
          <div className="empty-state">
            دریافت اطلاعات انجام نشد. برای تلاش مجدد از دکمه بروزرسانی استفاده کنید.
          </div>
        ) : roles.length === 0 ? (
          <div className="empty-state">
            هیچ نقشی از Zabbix دریافت نشد.
          </div>
        ) : (
          <div className="vehicle-table-wrap">
            <table className="vehicle-table role-table">
              <thead>
                <tr>
                  <th>شناسه</th>
                  <th>نام نقش</th>
                  <th>نوع نقش</th>
                  <th>وضعیت</th>
                </tr>
              </thead>
              <tbody>
                {roles.map((role) => (
                  <tr key={String(role.roleid)}>
                    <td className="vehicle-table__id">
                      {role.roleid}
                    </td>
                    <td>{role.name}</td>
                    <td>{roleTypeLabel(role.type)}</td>
                    <td>
                      <span className={`vehicle-enabled-badge ${
                        isReadOnly(role.readonly)
                          ? 'is-disabled'
                          : 'is-enabled'
                      }`}>
                        <span />
                        {isReadOnly(role.readonly) ? 'سیستمی' : 'قابل ویرایش'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
