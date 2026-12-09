import { useCallback, useEffect, useState } from 'react';
import { PageHeader } from '../../../shared/components/PageHeader';
import type { ApiClient } from '../../../shared/types/api-client';

interface ZabbixRole {
  roleid: string | number;
  name: string;
  type: string | number;
  readonly?: boolean | number | string;
}

export interface RolesResponse {
  roles: ZabbixRole[];
  can_manage_roles: boolean;
}

interface RoleManagementPageProps {
  client: ApiClient;
  onMenuClick: () => void;
  initialData: RolesResponse;
}

function roleTypeLabel(type: string | number): string {
  switch (String(type)) {
    case '1': return 'کاربر (User)';
    case '2': return 'مدیر (Admin)';
    case '3': return 'مدیر ارشد (Super Admin)';
    default: return 'نامشخص';
  }
}

function isReadOnly(value: ZabbixRole['readonly']): boolean {
  return value === true || value === 1 || value === '1';
}

export function RoleManagementPage({
  client,
  onMenuClick,
  initialData,
}: RoleManagementPageProps) {
  const [roles, setRoles] = useState<ZabbixRole[]>(initialData.roles);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadRoles = useCallback(async () => {
    setRefreshing(true);
    setError('');

    try {
      const response = await client.get('/api/management/roles') as RolesResponse;
      if (!response || !Array.isArray(response.roles)) {
        throw new Error('ساختار پاسخ فهرست نقش‌ها معتبر نیست.');
      }
      setRoles(response.roles);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'دریافت فهرست نقش‌ها ناموفق بود.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [client]);

  useEffect(() => {
    setRoles(initialData.roles);
  }, [initialData.roles]);

  return (
    <>
      <PageHeader
        title="مدیریت نقش‌ها"
        subtitle="راهنمای مدیریت نقش‌ها و مجوزها در رابط اصلی Zabbix"
        showRefresh
        refreshing={refreshing}
        disabled={loading}
        onRefresh={() => void loadRoles()}
        onMenuClick={onMenuClick}
      />

      <section className="content-panel role-management">
        <div className="section-heading">
          <div>
            <span className="section-kicker">ZABBIX ACCESS CONTROL</span>
            <h2>راهنمای مدیریت نقش‌ها</h2>
            <p>
              ساخت، ویرایش و حذف نقش‌ها و تنظیم مجوزهای آن‌ها فقط از طریق رابط اصلی Zabbix انجام می‌شود.
            </p>
          </div>
          <div className="role-toolbar">
            <span className="role-count">{roles.length} نقش</span>
          </div>
        </div>

        {error && <div className="health-notice danger" role="alert">{error}</div>}

        <div className="role-guide">
          <section className="role-guide__intro">
            <h3>۱. ورود به مدیریت نقش‌ها در Zabbix</h3>
            <ol>
              <li>وارد رابط اصلی Zabbix شوید.</li>
              <li>از منوی اصلی وارد بخش <b>Users</b> شوید.</li>
              <li>گزینه <b>User roles</b> را انتخاب کنید.</li>
              <li>در این صفحه می‌توانید نقش‌های موجود را مشاهده و مدیریت کنید.</li>
            </ol>
          </section>

          <section className="role-guide__section">
            <h3>۲. افزودن، ویرایش و حذف نقش</h3>
            <div className="role-guide__steps">
              <article>
                <span className="role-guide__step">افزودن نقش</span>
                <p>
                  گزینه <b>Create user role</b> را انتخاب کنید، نام نقش و نوع آن را مشخص کنید،
                  مجوزهای موردنیاز را تنظیم و نقش را ذخیره کنید.
                </p>
              </article>
              <article>
                <span className="role-guide__step">ویرایش نقش</span>
                <p>
                  نقش موردنظر را از فهرست باز کنید، تنظیمات و مجوزهای آن را تغییر دهید
                  و تغییرات را ذخیره کنید. تغییر نقش بر تمام کاربران دارای آن نقش اثر می‌گذارد.
                </p>
              </article>
              <article>
                <span className="role-guide__step">حذف نقش</span>
                <p>
                  نقش موردنظر را انتخاب و حذف کنید. نقش‌های سیستمی قابل حذف نیستند
                  و نقش‌هایی که به کاربران تخصیص دارند ممکن است تا زمان رفع وابستگی قابل حذف نباشند.
                </p>
              </article>
            </div>
          </section>

          <section className="role-guide__section">
            <h3>۳. آشنایی با مجوزهای نقش</h3>
            <p className="role-guide__description">
              مجوزهای نقش تعیین می‌کنند کاربر در رابط Zabbix چه بخش‌هایی را ببیند،
              از چه قابلیت‌هایی استفاده کند و چه عملیاتی انجام دهد.
            </p>

            <div className="role-guide__permission">
              <h4>الف) رابط کاربری (UI)</h4>
              <p>
                مشخص می‌کند کاربر به کدام صفحات و بخش‌های رابط Zabbix دسترسی داشته باشد؛
                مانند داشبورد، مانیتورینگ، مشکلات، موجودی، گزارش‌ها و نقشه‌ها.
              </p>
              <ul>
                <li><b>Default access:</b> وضعیت پیش‌فرض دسترسی به بخش‌هایی که جداگانه تعیین نشده‌اند.</li>
                <li><b>هر بخش:</b> می‌توان دسترسی به صفحات مشخص را مجاز یا مسدود کرد.</li>
              </ul>
            </div>

            <div className="role-guide__permission">
              <h4>ب) سرویس‌ها (Services)</h4>
              <p>
                دسترسی کاربر به قابلیت مدیریت سرویس‌ها و ساختار وابستگی سرویس‌ها را کنترل می‌کند.
              </p>
              <ul>
                <li><b>Read:</b> مشاهده سرویس‌ها.</li>
                <li><b>Write:</b> ایجاد یا تغییر سرویس‌ها، در محدوده مجاز.</li>
                <li><b>Mode:</b> تعیین می‌کند دسترسی شامل همه سرویس‌ها باشد یا به موارد انتخاب‌شده محدود شود.</li>
                <li><b>Tag و Value:</b> برای محدودکردن دامنه سرویس‌ها بر اساس برچسب و مقدار آن استفاده می‌شوند.</li>
              </ul>
            </div>

            <div className="role-guide__permission">
              <h4>ج) ماژول‌ها (Modules)</h4>
              <p>
                تعیین می‌کند کاربر اجازه استفاده از کدام ماژول‌های نصب‌شده در Zabbix را داشته باشد.
                این تنظیم با نصب یا فعال‌سازی خود ماژول تفاوت دارد.
              </p>
              <ul>
                <li><b>Default access:</b> وضعیت پیش‌فرض دسترسی به ماژول‌ها.</li>
                <li><b>Module access:</b> مجاز یا مسدودکردن دسترسی به هر ماژول مشخص.</li>
              </ul>
            </div>

            <div className="role-guide__permission">
              <h4>د) رابط برنامه‌نویسی (API)</h4>
              <p>
                مشخص می‌کند کاربر بتواند از API زبیکس استفاده کند یا خیر و کدام متدهای API
                برای او مجاز یا مسدود باشند.
              </p>
              <ul>
                <li><b>API access:</b> فعال یا غیرفعال‌کردن دسترسی API برای نقش.</li>
                <li><b>API mode:</b> تعیین می‌کند متدهای فهرست‌شده مسدود شوند یا فقط همان متدها مجاز باشند.</li>
                <li><b>API methods:</b> نام متدهایی که محدودیت روی آن‌ها اعمال می‌شود.</li>
              </ul>
              <p className="role-guide__note">
                محدودکردن API جایگزین کنترل دسترسی سمت سرور و مجوزهای واقعی کاربر نیست.
              </p>
            </div>

            <div className="role-guide__permission">
              <h4>هـ) عملیات (Actions)</h4>
              <p>
                اجازه انجام عملیات مشخص در Zabbix را کنترل می‌کند؛ از جمله تأیید مشکل،
                بستن مشکل، تغییر شدت، ثبت توضیح برای مشکل و اجرای اسکریپت.
              </p>
              <ul>
                <li><b>Default access:</b> وضعیت پیش‌فرض مجوز عملیات.</li>
                <li><b>هر عملیات:</b> می‌توان قابلیت‌های مشخص را جداگانه مجاز یا مسدود کرد.</li>
              </ul>
            </div>
          </section>

          <section className="role-guide__section">
            <h3>۴. انواع نقش</h3>
            <div className="role-guide__types">
              <article>
                <b>User (کاربر)</b>
                <p>برای کاربران عادی با دسترسی محدود و متناسب با وظایفشان.</p>
              </article>
              <article>
                <b>Admin (مدیر)</b>
                <p>برای مدیران Zabbix با اختیارات مدیریتی بیشتر، طبق محدودیت‌های نوع نقش.</p>
              </article>
              <article>
                <b>Super Admin (مدیر ارشد)</b>
                <p>برای مدیریت کامل Zabbix و تنظیمات مدیریتی سطح بالا.</p>
              </article>
            </div>
            <p className="role-guide__warning">
              نقش‌های سیستمی و برخی نقش‌های پیش‌فرض Zabbix قابل ویرایش یا حذف نیستند.
              برای نیازهای جدید، معمولاً یک نقش مستقل ایجاد کنید.
            </p>
          </section>

          <section className="role-guide__section">
            <h3>۵. تفاوت نقش با دسترسی به میزبان‌ها و گروه‌ها</h3>
            <p>
              نقش، قابلیت‌ها و بخش‌های قابل استفاده در Zabbix را کنترل می‌کند؛
              اما مجوز مشاهده یا تغییر داده‌های Hostها و Host Groupها از طریق گروه‌های کاربری
              (User groups) و بخش مجوزهای آن‌ها تعیین می‌شود.
            </p>
            <p>
              برای محدودکردن دسترسی یک کاربر به خودروها یا گروه <b>vehicles</b>،
              باید مجوزهای گروه کاربری مربوط را نیز در Zabbix بررسی کنید.
              صرفاً تغییر Role برای تعیین دسترسی به خودروها کافی نیست.
            </p>
          </section>

          <section className="role-guide__section">
            <h3>۶. تخصیص نقش به کاربر</h3>
            <ol>
              <li>در Zabbix وارد بخش <b>Users → Users</b> شوید.</li>
              <li>کاربر موردنظر را ایجاد یا ویرایش کنید.</li>
              <li>در تنظیمات حساب کاربری، نقش مناسب را در قسمت <b>Role</b> انتخاب کنید.</li>
              <li>مجوزهای گروه کاربری و دسترسی به Host Groupهای موردنیاز را نیز بررسی کنید.</li>
              <li>تغییرات را ذخیره و دسترسی کاربر را آزمایش کنید.</li>
            </ol>
          </section>

          <section className="role-guide__notice">
            <h3>نکات امنیتی مهم</h3>
            <ul>
              <li>به کاربران فقط مجوزهایی را بدهید که برای وظایفشان لازم دارند.</li>
              <li>از تخصیص نقش Super Admin به کاربران عادی خودداری کنید.</li>
              <li>پیش از تغییر یک نقش مشترک، کاربران دارای آن نقش را بررسی کنید.</li>
              <li>مجوزهای Role و User Group را در کنار هم بررسی کنید؛ هر دو در دسترسی نهایی مؤثرند.</li>
              <li>تغییرات نقش‌ها فقط در رابط اصلی Zabbix انجام می‌شود؛ این صفحه در Fleet صرفاً راهنما و نمایش فهرست نقش‌هاست.</li>
            </ul>
          </section>
        </div>

        <div className="role-list-heading">
          <div>
            <h3>فهرست نقش‌های تعریف‌شده در Zabbix</h3>
            <p>این فهرست فقط جهت مشاهده است؛ برای تغییر نقش‌ها از رابط اصلی Zabbix استفاده کنید.</p>
          </div>
        </div>

        {loading ? (
          <div className="empty-state">در حال دریافت نقش‌ها...</div>
        ) : roles.length === 0 ? (
          <div className="empty-state">هیچ نقشی از Zabbix دریافت نشد.</div>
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
                    <td className="vehicle-table__id">{role.roleid}</td>
                    <td>{role.name}</td>
                    <td>{roleTypeLabel(role.type)}</td>
                    <td>
                      <span className={`vehicle-enabled-badge ${
                        isReadOnly(role.readonly) ? 'is-disabled' : 'is-enabled'
                      }`}>
                        <span />
                        {isReadOnly(role.readonly) ? 'سیستمی' : 'قابل مدیریت در Zabbix'}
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
