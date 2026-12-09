import { useCallback, useEffect, useRef, useState } from 'react';
import { PageHeader } from '../../../shared/components/PageHeader';
import type { ApiClient } from '../../../shared/types/api-client';

interface ZabbixRole {
  roleid: string | number;
  name: string;
  type: string | number;
  readonly?: boolean | number | string;
  rules?: unknown;
}

interface ZabbixUser {
  userid: string | number;
  username: string;
  roleid: string | number;
}

export interface RolesResponse {
  roles: ZabbixRole[];
  users?: ZabbixUser[];
  users_available?: boolean;
  can_manage_roles: boolean;
}

interface RoleManagementPageProps {
  client: ApiClient;
  onMenuClick: () => void;
  initialData: RolesResponse;
}

type RoleAction = 'create' | 'edit' | 'delete' | 'assign';

const actionLabels: Record<RoleAction, string> = {
  create: 'ایجاد نقش جدید',
  edit: 'ویرایش نقش',
  delete: 'حذف نقش',
  assign: 'تخصیص نقش به کاربر',
};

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

function sameId(a: string | number, b: string | number): boolean {
  return String(a) === String(b);
}

function roleSignature(role: ZabbixRole): string {
  return JSON.stringify({
    name: role.name,
    type: role.type,
    readonly: role.readonly,
    rules: role.rules ?? null,
  });
}

export function RoleManagementPage({
  client,
  onMenuClick,
  initialData,
}: RoleManagementPageProps) {
  const [roles, setRoles] = useState<ZabbixRole[]>(initialData.roles ?? []);
  const [users, setUsers] = useState<ZabbixUser[]>(initialData.users ?? []);
  const [usersAvailable, setUsersAvailable] = useState(initialData.users_available !== false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [wizardAction, setWizardAction] = useState<RoleAction | null>(null);
  const [selectedRoleId, setSelectedRoleId] = useState('');
  const [selectedUserId, setSelectedUserId] = useState('');
  const [baseline, setBaseline] = useState<{
    roles: ZabbixRole[];
    users: ZabbixUser[];
  } | null>(null);
  const [frameSrc, setFrameSrc] = useState('zabbix.php?action=userrole.list');
  const [frameLoaded, setFrameLoaded] = useState(false);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const frameRef = useRef<HTMLIFrameElement>(null);

  const loadRoles = useCallback(async (silent = false) => {
    if (!silent) setRefreshing(true);

    try {
      const response = await client.get('/api/management/roles') as RolesResponse;

      if (!response || !Array.isArray(response.roles)) {
        throw new Error('ساختار پاسخ Zabbix معتبر نیست.');
      }

      setRoles(response.roles);
      setUsers(Array.isArray(response.users) ? response.users : []);
      setUsersAvailable(response.users_available === true);
      setError('');
      setLastChecked(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'دریافت اطلاعات از Zabbix ناموفق بود.');
    } finally {
      if (!silent) setRefreshing(false);
    }
  }, [client]);

  useEffect(() => {
    setRoles(initialData.roles ?? []);
    setUsers(initialData.users ?? []);
    setUsersAvailable(initialData.users_available === true);
  }, [initialData]);

  useEffect(() => {
    if (!wizardAction) return undefined;

    const timer = window.setInterval(() => {
      void loadRoles(true);
    }, 4000);

    return () => window.clearInterval(timer);
  }, [wizardAction, loadRoles]);

  const selectedRole = roles.find((role) => sameId(role.roleid, selectedRoleId));
  const selectedUser = users.find((user) => sameId(user.userid, selectedUserId));

  let changeConfirmed = false;
  let changeDescription = '';

  if (wizardAction && baseline) {
    if (wizardAction === 'create') {
      const created = roles.find(
        (role) => !baseline.roles.some((old) => sameId(old.roleid, role.roleid))
      );
      changeConfirmed = Boolean(created);
      if (created) changeDescription = `نقش «${created.name}» در Zabbix ایجاد شد.`;
    }

    if (wizardAction === 'edit' && selectedRoleId) {
      const before = baseline.roles.find((role) => sameId(role.roleid, selectedRoleId));
      const after = roles.find((role) => sameId(role.roleid, selectedRoleId));

      changeConfirmed = Boolean(
        before && after && roleSignature(before) !== roleSignature(after)
      );

      if (changeConfirmed && after) {
        changeDescription = `تغییرات نقش «${after.name}» در Zabbix ثبت شد.`;
      }
    }

    if (wizardAction === 'delete' && selectedRoleId) {
      const before = baseline.roles.find((role) => sameId(role.roleid, selectedRoleId));
      const stillExists = roles.some((role) => sameId(role.roleid, selectedRoleId));

      changeConfirmed = Boolean(before && !stillExists);
      if (changeConfirmed) changeDescription = 'نقش انتخاب‌شده از فهرست نقش‌های Zabbix حذف شد.';
    }

    if (wizardAction === 'assign' && selectedRoleId && selectedUserId) {
      const before = baseline.users.find((user) => sameId(user.userid, selectedUserId));
      const after = users.find((user) => sameId(user.userid, selectedUserId));

      changeConfirmed = Boolean(
        before && after &&
        !sameId(before.roleid, selectedRoleId) &&
        sameId(after.roleid, selectedRoleId)
      );

      if (changeConfirmed && after) {
        changeDescription = `نقش انتخاب‌شده به کاربر «${after.username}» تخصیص داده شد.`;
      }
    }
  }

  const expectedAction = wizardAction === 'assign' ? 'user.list' : 'userrole.list';

  const handleFrameLoad = () => {
    try {
      const frameWindow = frameRef.current?.contentWindow;
      const href = frameWindow?.location.href ?? '';
      const actualAction = new URL(href, window.location.href).searchParams.get('action');
      const isExpectedPage = actualAction === expectedAction;

      setFrameLoaded(isExpectedPage);

      if (isExpectedPage && frameWindow?.document?.head) {
        const document = frameWindow.document;
        const styleId = 'fleet-role-workspace-clean-view';

        if (!document.getElementById(styleId)) {
          const style = document.createElement('style');
          style.id = styleId;
          style.textContent = `
            #sidebar,
            #header,
            #footer,
            #footer-sig,
            .sidebar,
            .top-nav,
            .header,
            .footer {
              display: none !important;
            }

            #page {
              margin: 0 !important;
              margin-left: 0 !important;
              margin-right: 0 !important;
              width: 100% !important;
            }

            #content {
              margin: 0 !important;
              padding: 12px !important;
            }

            html,
            body {
              margin: 0 !important;
              min-width: 0 !important;
              overflow-x: hidden !important;
            }
          `;
          document.head.appendChild(style);
        }
      }
    } catch {
      setFrameLoaded(false);
    }
  };

  const startWizard = (action: RoleAction) => {
    setBaseline({
      roles: roles.map((role) => ({ ...role })),
      users: users.map((user) => ({ ...user })),
    });
    setSelectedRoleId('');
    setSelectedUserId('');
    setFrameLoaded(false);
    setWizardAction(action);
    setFrameSrc(
      action === 'assign'
        ? 'zabbix.php?action=user.list'
        : 'zabbix.php?action=userrole.list'
    );
  };

  const closeWizard = () => {
    setWizardAction(null);
    setBaseline(null);
    setSelectedRoleId('');
    setSelectedUserId('');
    setFrameLoaded(false);
  };

  const targetReady = wizardAction === 'create'
    ? true
    : wizardAction === 'assign'
      ? Boolean(selectedRoleId && selectedUserId && usersAvailable)
      : Boolean(selectedRoleId);

  const steps = [
    {
      title: 'انتخاب عملیات و مورد هدف',
      description: wizardAction === 'create'
        ? 'برای ایجاد نقش، مورد دیگری لازم نیست.'
        : wizardAction === 'assign'
          ? 'نقش مقصد و کاربر موردنظر را انتخاب کنید.'
          : 'نقشی را که قصد تغییر یا حذف آن را دارید انتخاب کنید.',
      done: targetReady,
    },
    {
      title: 'بازکردن صفحه اصلی Zabbix',
      description: 'صفحه بومی Zabbix در کنار راهنما نمایش داده می‌شود.',
      done: frameLoaded,
    },
    {
      title: 'انجام و ذخیره عملیات در Zabbix',
      description: 'پس از ذخیره، وضعیت واقعی از API خوانده می‌شود.',
      done: changeConfirmed,
    },
    {
      title: 'تأیید نهایی',
      description: 'تغییر مشاهده‌شده در Zabbix به‌صورت خودکار تأیید می‌شود.',
      done: changeConfirmed,
    },
  ];

  const activeStep = steps.findIndex((step) => !step.done);
  const completedCount = steps.filter((step) => step.done).length;

  return (
    <>
      <PageHeader
        title="مدیریت نقش‌ها"
        subtitle="فهرست نقش‌ها و راهنمای مرحله‌ای مدیریت در Zabbix"
        showRefresh
        refreshing={refreshing}
        disabled={refreshing}
        onRefresh={() => void loadRoles()}
        onMenuClick={onMenuClick}
      />

      <section className="content-panel role-management role-management--timeline">
        {error && <div className="health-notice danger" role="alert">{error}</div>}

        <div className="role-list-heading role-list-heading--top">
          <div>
            <h3>فهرست نقش‌های تعریف‌شده در Zabbix</h3>
            <p>این فهرست فقط خواندنی است؛ تغییرات نقش‌ها در پنل اصلی Zabbix انجام می‌شود.</p>
          </div>
          <span className="role-count">{roles.length} نقش</span>
        </div>

        {roles.length === 0 ? (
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

        {!wizardAction ? (
          <div className="role-wizard-launch">
            <div>
              <span className="section-kicker">GUIDED ZABBIX WORKFLOW</span>
              <h3>نوع عملیات موردنظر را انتخاب کنید</h3>
              <p>
                راهنمای مرحله‌ای و صفحه اصلی Zabbix هم‌زمان نمایش داده می‌شوند.
                پیشرفت مراحل با بررسی اطلاعات واقعی Zabbix انجام می‌شود.
              </p>
            </div>
            <div className="role-wizard-actions">
              <button type="button" onClick={() => startWizard('create')}>ایجاد نقش</button>
              <button type="button" onClick={() => startWizard('edit')}>ویرایش نقش</button>
              <button type="button" onClick={() => startWizard('delete')}>حذف نقش</button>
              <button type="button" onClick={() => startWizard('assign')}>تخصیص نقش به کاربر</button>
            </div>
          </div>
        ) : (
          <div className="role-workspace">
            <aside className="role-timeline-panel">
              <div className="role-timeline-heading">
                <div>
                  <span className="section-kicker">راهنمای هم‌زمان</span>
                  <h3>{actionLabels[wizardAction]}</h3>
                </div>
                <button type="button" className="role-wizard-close" onClick={closeWizard}>
                  بستن راهنما
                </button>
              </div>

              <div className="role-progress">
                <div className="role-progress__labels">
                  <span>پیشرفت مراحل</span>
                  <b>{completedCount} از {steps.length}</b>
                </div>
                <div className="role-progress__track">
                  <span style={{ width: `${(completedCount / steps.length) * 100}%` }} />
                </div>
              </div>

              <ol className="role-timeline">
                {steps.map((step, index) => (
                  <li
                    key={step.title}
                    className={[
                      step.done ? 'is-done' : '',
                      index === activeStep ? 'is-current' : '',
                    ].filter(Boolean).join(' ')}
                  >
                    <span className="role-timeline__marker">
                      {step.done ? '✓' : index + 1}
                    </span>
                    <div className="role-timeline__content">
                      <b>{step.title}</b>
                      <p>{step.description}</p>
                      <small>
                        {step.done ? 'تکمیل‌شده' : index === activeStep ? 'در حال انجام' : 'در انتظار'}
                      </small>
                    </div>
                  </li>
                ))}
              </ol>

              {wizardAction !== 'create' && (
                <div className="role-wizard-target">
                  <label htmlFor="role-target">
                    {wizardAction === 'assign' ? 'نقش مقصد' : 'نقش موردنظر'}
                  </label>
                  <select
                    id="role-target"
                    value={selectedRoleId}
                    onChange={(event) => setSelectedRoleId(event.target.value)}
                  >
                    <option value="">انتخاب نقش</option>
                    {roles
                      .filter((role) => wizardAction === 'assign' || !isReadOnly(role.readonly))
                      .map((role) => (
                        <option key={String(role.roleid)} value={String(role.roleid)}>
                          {role.name}
                        </option>
                      ))}
                  </select>
                </div>
              )}

              {wizardAction === 'assign' && (
                <div className="role-wizard-target">
                  <label htmlFor="user-target">کاربر مقصد</label>
                  {usersAvailable ? (
                    <select
                      id="user-target"
                      value={selectedUserId}
                      onChange={(event) => setSelectedUserId(event.target.value)}
                    >
                      <option value="">انتخاب کاربر</option>
                      {users.map((user) => (
                        <option key={String(user.userid)} value={String(user.userid)}>
                          {user.username}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <p className="role-wizard-warning">
                      فهرست کاربران از API قابل دریافت نیست؛ تأیید خودکار تخصیص نقش امکان‌پذیر نیست.
                    </p>
                  )}
                </div>
              )}

              {wizardAction === 'edit' && selectedRole && (
                <p className="role-wizard-hint">
                  نقش انتخاب‌شده: <b>{selectedRole.name}</b>
                </p>
              )}

              {wizardAction === 'assign' && selectedUser && (
                <p className="role-wizard-hint">
                  کاربر انتخاب‌شده: <b>{selectedUser.username}</b>
                </p>
              )}

              {changeConfirmed && (
                <div className="role-wizard-success" role="status">
                  <b>عملیات تأیید شد</b>
                  <p>{changeDescription}</p>
                </div>
              )}

              {!changeConfirmed && lastChecked && (
                <p className="role-wizard-last-check">
                  آخرین بررسی: {lastChecked.toLocaleTimeString('fa-IR')}
                </p>
              )}

              <div className="role-wizard-footer">
                <button type="button" onClick={() => void loadRoles()} disabled={refreshing}>
                  بررسی دوباره وضعیت
                </button>
                {changeConfirmed && (
                  <button type="button" onClick={closeWizard}>پایان راهنما</button>
                )}
              </div>
            </aside>

            <section className="role-zabbix-panel">
              <div className="role-zabbix-heading">
                <div>
                  <span className="section-kicker">ZABBIX NATIVE INTERFACE</span>
                  <h3>{wizardAction === 'assign' ? 'مدیریت کاربران' : 'مدیریت نقش‌های کاربری'}</h3>
                </div>
                <a href={frameSrc} target="_blank" rel="noopener noreferrer">
                  بازکردن در زبانه جداگانه
                </a>
              </div>

              {!targetReady && (
                <div className="role-zabbix-hint">
                  ابتدا مورد هدف را در راهنمای کنار صفحه انتخاب کنید.
                </div>
              )}

              <div className="role-zabbix-frame-wrap">
                <iframe
                  ref={frameRef}
                  key={frameSrc}
                  src={frameSrc}
                  title="صفحه اصلی مدیریت Zabbix"
                  onLoad={handleFrameLoad}
                  className="role-zabbix-frame"
                />
              </div>

              {!frameLoaded && (
                <p className="role-zabbix-note">
                  اگر صفحه نمایش داده نشد، ممکن است تنظیم امنیت فریم Zabbix نمایش داخل صفحه را محدود کرده باشد.
                  از پیوند بازکردن در زبانه جداگانه استفاده کنید. در این حالت مرحله نمایش صفحه تا تأیید واقعی تکمیل نمی‌شود.
                </p>
              )}
            </section>
          </div>
        )}
      </section>
    </>
  );
}
