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
  const [roleFormOpened, setRoleFormOpened] = useState(false);
  const [roleNameEntered, setRoleNameEntered] = useState(false);
  const [roleTypeSelected, setRoleTypeSelected] = useState(false);
  const [uiPermissionItems, setUiPermissionItems] = useState<Array<{
    name: string; label: string; description: string; changed: boolean;
  }>>([]);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const frameRef = useRef<HTMLIFrameElement>(null);
  const uiPermissionsBaselineRef = useRef<{
    key: string; values: Record<string, boolean>;
  } | null>(null);
  const uiPermissionDisplayRef = useRef('');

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


  const describeUiPermission = (label: string, name: string): string => {
    const key = `${label} ${name}`.toLowerCase();

    if (key.includes('dashboard'))
      return 'نمایش داشبوردها و خلاصه وضعیت سامانه.';
    if (key.includes('problems'))
      return 'مشاهده مشکلات فعال، هشدارها و رویدادهای نیازمند رسیدگی.';
    if (key.includes('latest data'))
      return 'مشاهده آخرین مقادیر و داده‌های دریافتی از تجهیزات.';
    if (key.includes('maps'))
      return 'مشاهده نقشه‌ها و ارتباط اجزای زیرساخت.';
    if (key.includes('discovery'))
      return 'مشاهده اطلاعات کشف خودکار تجهیزات و منابع شبکه.';
    if (key.includes('service actions'))
      return 'مشاهده عملیات و اقدامات مرتبط با سرویس‌ها.';
    if (key.includes('services'))
      return 'مشاهده سرویس‌های پایش‌شده و وضعیت وابستگی آن‌ها.';
    if (key.includes('sla report'))
      return 'مشاهده گزارش میزان تحقق توافق سطح خدمت (SLA).';
    if (key.includes('sla'))
      return 'مشاهده سرویس‌ها و شاخص‌های توافق سطح خدمت.';
    if (key.includes('inventory overview'))
      return 'مشاهده نمای کلی موجودی و اطلاعات ثبت‌شده تجهیزات.';
    if (key.includes('inventory'))
      return 'مشاهده اطلاعات شناسنامه‌ای و موجودی تجهیزات.';
    if (key.includes('system information'))
      return 'مشاهده اطلاعات کلی و فنی سامانه Zabbix.';
    if (key.includes('scheduled reports'))
      return 'مشاهده گزارش‌هایی که برای ارسال زمان‌بندی شده‌اند.';
    if (key.includes('availability report'))
      return 'مشاهده گزارش دسترس‌پذیری میزبان‌ها و سرویس‌ها.';
    if (key.includes('triggers top 100'))
      return 'مشاهده فهرست محرک‌ها با بیشترین رخداد یا اهمیت.';
    if (key.includes('audit'))
      return 'مشاهده سوابق ممیزی و تغییرات انجام‌شده در سامانه.';
    if (key.includes('action log'))
      return 'مشاهده سوابق اجرای عملیات و اقدامات خودکار.';
    if (key.includes('notifications'))
      return 'مشاهده اعلان‌ها و پیام‌های ثبت‌شده در سامانه.';
    if (key.includes('host groups'))
      return 'مشاهده گروه‌بندی میزبان‌ها و تجهیزات.';
    if (key.includes('templates'))
      return 'مشاهده الگوهای پایش و تنظیمات قابل‌اعمال به میزبان‌ها.';
    if (key.includes('maintenance'))
      return 'مشاهده بازه‌های تعمیر و نگهداری تعریف‌شده.';
    if (key.includes('event correlation'))
      return 'مشاهده تنظیمات همبستگی رویدادها و ارتباط رخدادها.';
    if (key.includes('proxies'))
      return 'مشاهده پراکسی‌های Zabbix و وضعیت ارتباط آن‌ها.';
    if (key.includes('authentication'))
      return 'مشاهده تنظیمات روش‌های احراز هویت کاربران.';
    if (key.includes('user groups'))
      return 'مشاهده گروه‌های کاربری و عضویت کاربران.';
    if (key.includes('user roles'))
      return 'مشاهده نقش‌ها و سطح قابلیت‌های تعریف‌شده برای کاربران.';
    if (key.includes('users'))
      return 'مشاهده فهرست حساب‌های کاربری سامانه.';
    if (key.includes('media types'))
      return 'مشاهده روش‌ها و کانال‌های ارسال اعلان.';
    if (key.includes('scripts'))
      return 'مشاهده اسکریپت‌های تعریف‌شده برای اجرای عملیات.';
    if (key.includes('queue'))
      return 'مشاهده صف پردازش داده‌ها و وضعیت تأخیر جمع‌آوری.';
    if (key.includes('default access'))
      return 'تعیین دسترسی پیش‌فرض به بخش‌های رابط کاربری جدید.';
    if (key.includes('hosts'))
      return 'مشاهده میزبان‌ها، تجهیزات و اطلاعات پایش آن‌ها.';
    if (key.includes('reports'))
      return 'مشاهده گزارش‌ها و اطلاعات تحلیلی سامانه.';
    if (key.includes('actions'))
      return 'مشاهده عملیات و اقدامات تعریف‌شده در Zabbix.';
    if (key.includes('configuration'))
      return 'مشاهده بخش تنظیمات و پیکربندی زیرساخت پایش.';
    if (key.includes('administration'))
      return 'مشاهده امکانات مدیریتی و تنظیمات عمومی سامانه.';

    return `کنترل نمایش بخش «${label}» در رابط کاربری Zabbix.`;
  };

  const expectedActionPrefix = wizardAction === 'assign' ? 'user.' : 'userrole.';

  const handleFrameLoad = () => {
    try {
      const frameWindow = frameRef.current?.contentWindow;
      const href = frameWindow?.location.href ?? '';
      const actualAction = new URL(href, window.location.href).searchParams.get('action');
      const isExpectedPage = Boolean(
        actualAction && actualAction.startsWith(expectedActionPrefix)
      );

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
            #sidebar-nav,
            #header-nav,
            #page-header,
            .sidebar,
            .sidebar-nav,
            .sidebar-menu,
            .top-nav,
            .header,
            .footer,
            .navbar,
            .topbar,
            .main-header,
            .layout-side-nav {
              display: none !important;
            }

            html,
            body {
              margin: 0 !important;
              padding: 0 !important;
              min-width: 0 !important;
              max-width: 100% !important;
              width: 100% !important;
              overflow-x: hidden !important;
            }

            #page,
            #content,
            .wrapper,
            .main-content {
              margin: 0 !important;
              margin-left: 0 !important;
              margin-right: 0 !important;
              padding: 10px !important;
              width: 100% !important;
              max-width: 100% !important;
              min-width: 0 !important;
              box-sizing: border-box !important;
            }

            #content *,
            .wrapper * {
              box-sizing: border-box;
              max-width: 100%;
            }

            #content input,
            #content select,
            #content textarea {
              max-width: 100% !important;
            }

            #content table {
              max-width: 100% !important;
            }

            #content td,
            #content th,
            #content label,
            #content p {
              overflow-wrap: anywhere;
            }

            @media (max-width: 900px) {
              #content {
                padding: 6px !important;
              }

              #content table {
                font-size: 11px !important;
              }
            }
          `;
          document.head.appendChild(style);
        }
      }
    } catch {
      setFrameLoaded(false);
    setRoleFormOpened(false);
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
    setRoleFormOpened(false);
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
    setRoleFormOpened(false);
  };

  useEffect(() => {
    if (!wizardAction || !frameLoaded || (wizardAction !== 'create' && wizardAction !== 'edit')) {
      setRoleFormOpened(false);
      setRoleNameEntered(false);
      setRoleTypeSelected(false);
      setUiPermissionItems([]);
      uiPermissionsBaselineRef.current = null;
      uiPermissionDisplayRef.current = '';
      return;
    }

    uiPermissionsBaselineRef.current = null;
    uiPermissionDisplayRef.current = '';
    setUiPermissionItems([]);

    let disposed = false;

    const inspectRoleForm = () => {
      try {
        const frameWindow = frameRef.current?.contentWindow;
        const document = frameWindow?.document;
        if (!document) {
          if (!disposed) setRoleFormOpened(false);
          return;
        }

        const href = frameWindow.location.href;
        const url = new URL(href, window.location.href);
        const action = url.searchParams.get('action') || '';
        const queryRoleId = url.searchParams.get('roleid') || '';

        const matchingForm = Array.from(document.forms).find((form) => {
          const nameField = form.querySelector(
            'input[name="name"], input[id="name"]'
          );
          const typeField = form.querySelector(
            '[name="type"], #type'
          );
          return Boolean(nameField && typeField);
        });

        const hiddenRoleId = matchingForm?.querySelector(
          'input[name="roleid"], input[name="role_id"]'
        ) as HTMLInputElement | null;

        const actualRoleId = queryRoleId || hiddenRoleId?.value || '';
        const isRoleEditPage = action.startsWith('userrole.');
        const isCorrectOperation = wizardAction === 'create'
          ? isRoleEditPage && !actualRoleId
          : isRoleEditPage && Boolean(actualRoleId) &&
            (!selectedRoleId || String(actualRoleId) === String(selectedRoleId));

        const detected = Boolean(matchingForm && isCorrectOperation);

        const nameField = matchingForm?.querySelector(
          'input[name="name"], input[id="name"]'
        ) as HTMLInputElement | null;

        const hasRoleName = Boolean(
          detected && nameField && nameField.value.trim().length > 0
        );

        const typeField = matchingForm?.querySelector(
          'input[type="hidden"][name="type"], select[name="type"], select#type, input[name="type"]:checked, input#type:checked'
        ) as HTMLInputElement | HTMLSelectElement | null;

        const selectedType = typeField?.value ?? '';
        const hasValidRoleType = Boolean(
          detected && ['1', '2', '3'].includes(String(selectedType))
        );

        // Read every actual UI permission checkbox from the Zabbix role form.
        if (detected && matchingForm) {
          const fields = Array.from(
            matchingForm.querySelectorAll<HTMLInputElement>(
              'input[type="checkbox"][name^="ui_"]'
            )
          );

          if (fields.length > 0) {
            const formKey = `${action}:${actualRoleId || 'new'}`;
            const currentValues: Record<string, boolean> = {};

            for (const field of fields) {
              currentValues[field.name] = field.checked;
            }

            let initial = uiPermissionsBaselineRef.current;

            if (!initial || initial.key !== formKey) {
              initial = { key: formKey, values: { ...currentValues } };
              uiPermissionsBaselineRef.current = initial;
            }

            const items = fields.map((field) => {
              const label = field.labels?.[0]?.textContent?.trim() || field.name;
              return {
                name: field.name,
                label,
                description: describeUiPermission(label, field.name),
                changed: initial!.values[field.name] !== field.checked,
              };
            });

            const displaySignature = JSON.stringify(items);

            if (uiPermissionDisplayRef.current !== displaySignature) {
              uiPermissionDisplayRef.current = displaySignature;
              if (!disposed) setUiPermissionItems(items);
            }
          }
        } else if (!disposed && uiPermissionDisplayRef.current !== '') {
          uiPermissionDisplayRef.current = '';
          setUiPermissionItems([]);
          uiPermissionsBaselineRef.current = null;
        }

        if (!disposed) {
          setRoleFormOpened(detected);
          setRoleNameEntered(hasRoleName);
          setRoleTypeSelected(hasValidRoleType);
        }
      }
      catch {
        if (!disposed) setRoleFormOpened(false);
      }
    };

    inspectRoleForm();
    const timer = window.setInterval(inspectRoleForm, 500);

    return () => {
      disposed = true;
      window.clearInterval(timer);
    };
  }, [wizardAction, frameLoaded, frameSrc, selectedRoleId]);

  const targetReady = wizardAction === 'create'
    ? true
    : wizardAction === 'assign'
      ? Boolean(selectedRoleId && selectedUserId && usersAvailable)
      : Boolean(selectedRoleId);

  const instructionSteps: Record<RoleAction, Array<{ title: string; description: string }>> = {
    create: [
      {
        title: 'بازکردن فرم ایجاد نقش',
        description: 'در صفحه User roles روی دکمه Create user role کلیک کنید تا فرم ساخت نقش جدید باز شود.',
      },
      {
        title: 'واردکردن نام نقش',
        description: 'در فیلد Name یک نام مشخص و قابل تشخیص وارد کنید. از نام‌های تکراری یا مبهم استفاده نکنید.',
      },
      {
        title: 'انتخاب نوع نقش',
        description: 'در قسمت User type نوع مناسب را انتخاب کنید: User برای کاربر عادی، Admin برای مدیر یا Super Admin برای مدیر ارشد.',
      },
      {
        title: 'تنظیم دسترسی‌های UI',
        description: 'به بخش Access to UI elements بروید. صفحات و منوهایی را که این نقش باید ببیند، مطابق مسئولیت کاربر تنظیم کنید.',
      },
      {
        title: 'تنظیم دسترسی‌های Services',
        description: 'در بخش Access to services، دسترسی سرویس‌ها را مشخص کنید؛ حالت دسترسی و مقادیر یا تگ‌های مجاز را بررسی کنید.',
      },
      {
        title: 'تنظیم دسترسی‌های Modules',
        description: 'در بخش Access to modules، دسترسی ماژول‌های موردنیاز را تعیین کنید و وضعیت Default access را بررسی کنید.',
      },
      {
        title: 'تنظیم دسترسی‌های API',
        description: 'در بخش Access to API methods، فعال‌بودن API و مجازبودن متدهای موردنیاز را بررسی کنید.',
      },
      {
        title: 'تنظیم دسترسی‌های Actions',
        description: 'در بخش Access to actions، مجوزهایی مانند Acknowledge، Close، تغییر Severity، ثبت Comment و اجرای Script را بررسی کنید.',
      },
      {
        title: 'بازبینی تنظیمات نقش',
        description: 'نام، نوع نقش و تمام پنج گروه دسترسی را دوباره بررسی کنید. دسترسی غیرضروری به نقش ندهید.',
      },
      {
        title: 'ذخیره نقش جدید',
        description: 'در پایان فرم روی Add کلیک کنید. تا زمانی که Zabbix نقش جدید را در API برنگردانده، ثبت موفق محسوب نمی‌شود.',
      },
    ],
    edit: [
      {
        title: 'بازکردن نقش موردنظر',
        description: 'در جدول User roles روی نام نقش انتخاب‌شده کلیک کنید تا فرم ویرایش همان نقش باز شود.',
      },
      {
        title: 'بررسی نام و نوع نقش',
        description: 'فیلد Name و نوع User type را بررسی کنید. فقط مواردی را تغییر دهید که واقعاً لازم است.',
      },
      {
        title: 'بازبینی دسترسی‌های UI',
        description: 'در Access to UI elements، دسترسی صفحات و منوها را بررسی و اصلاح کنید.',
      },
      {
        title: 'بازبینی دسترسی‌های Services',
        description: 'در Access to services، حالت دسترسی و محدودیت‌های تگ و مقدار را اصلاح کنید.',
      },
      {
        title: 'بازبینی دسترسی‌های Modules',
        description: 'در Access to modules، دسترسی ماژول‌ها و Default access را بررسی کنید.',
      },
      {
        title: 'بازبینی دسترسی‌های API',
        description: 'در Access to API methods، فعال‌بودن API و فهرست متدهای مجاز را بررسی کنید.',
      },
      {
        title: 'بازبینی دسترسی‌های Actions',
        description: 'در Access to actions، مجوزهای تأیید رویداد، بستن مشکل، تغییر شدت، Comment و اجرای Script را بررسی کنید.',
      },
      {
        title: 'بازبینی نهایی تغییرات',
        description: 'مطمئن شوید تغییرات با مسئولیت کاربر سازگارند و دسترسی مدیریتی غیرضروری ایجاد نشده است.',
      },
      {
        title: 'ذخیره تغییرات',
        description: 'روی Update کلیک کنید. تغییر فقط وقتی تأیید می‌شود که اطلاعات نقش در API زبیکس واقعاً تغییر کرده باشد.',
      },
    ],
    delete: [
      {
        title: 'بررسی نقش انتخاب‌شده',
        description: 'نام و شناسه نقش را با موردی که قصد حذف آن را دارید تطبیق دهید. حذف نقش اشتباه ممکن است دسترسی کاربران را مختل کند.',
      },
      {
        title: 'بررسی سیستمی نبودن نقش',
        description: 'نقش‌های سیستمی یا Read-only قابل حذف نیستند. اگر نقش قفل است، عملیات را متوقف کنید.',
      },
      {
        title: 'انتخاب ردیف نقش',
        description: 'در جدول User roles، چک‌باکس ردیف همان نقش را انتخاب کنید.',
      },
      {
        title: 'درخواست حذف',
        description: 'روی دکمه Delete کلیک کنید. قبل از تأیید، نام نقش انتخاب‌شده را دوباره بررسی کنید.',
      },
      {
        title: 'تأیید پنجره حذف',
        description: 'در پنجره تأیید Zabbix، حذف همان نقش را تأیید کنید. اگر نام نقش متفاوت است، عملیات را لغو کنید.',
      },
      {
        title: 'بررسی حذف واقعی',
        description: 'پس از حذف، Fleet فهرست نقش‌ها را دوباره از API می‌خواند. حذف فقط با ناپدیدشدن شناسه همان نقش تأیید می‌شود.',
      },
    ],
    assign: [
      {
        title: 'بازکردن فهرست کاربران',
        description: 'در صفحه Users، کاربر موردنظر را پیدا کنید. اگر فهرست محدود است، ابتدا فیلترهای صفحه را بررسی کنید.',
      },
      {
        title: 'بازکردن فرم کاربر',
        description: 'روی نام کاربر انتخاب‌شده کلیک کنید تا فرم ویرایش همان کاربر باز شود.',
      },
      {
        title: 'یافتن فیلد Role',
        description: 'در فرم کاربر، فیلد Role را پیدا کنید. این فیلد نقش اصلی کاربر در Zabbix را تعیین می‌کند.',
      },
      {
        title: 'انتخاب نقش مقصد',
        description: 'نقش موردنظر را در فیلد Role انتخاب کنید و مطمئن شوید نام نقش درست است.',
      },
      {
        title: 'بررسی سایر تنظیمات کاربر',
        description: 'بدون نیاز، گروه‌های کاربری، وضعیت حساب یا سایر مشخصات کاربر را تغییر ندهید.',
      },
      {
        title: 'ذخیره تخصیص نقش',
        description: 'روی Update کلیک کنید تا نقش جدید برای کاربر ذخیره شود.',
      },
      {
        title: 'تأیید تخصیص واقعی',
        description: 'Fleet مقدار roleid کاربر را دوباره از API می‌خواند. فقط تطابق آن با نقش مقصد، تخصیص را تأیید می‌کند.',
      },
    ],
  };

  const steps = [
    {
      title: 'انتخاب عملیات و مورد هدف',
      description: wizardAction === 'create'
        ? 'عملیات ایجاد نقش انتخاب شده است.'
        : wizardAction === 'assign'
          ? 'نقش مقصد و کاربر مقصد را از فهرست انتخاب کنید.'
          : 'نقش قابل مدیریت موردنظر را انتخاب کنید.',
      done: targetReady,
      kind: 'verified' as const,
    },
    {
      title: wizardAction === 'assign' ? 'بازکردن صفحه کاربران' : 'بازکردن صفحه نقش‌ها',
      description: wizardAction === 'assign'
        ? 'صفحه User list باید در پنل سمت چپ بارگذاری شود.'
        : 'صفحه User roles باید در پنل سمت چپ بارگذاری شود.',
      done: frameLoaded,
      kind: 'verified' as const,
    },
    ...(wizardAction ? instructionSteps[wizardAction] : []).map((step: { title: string; description: string }) => ({
      ...step,
      done: (
        (wizardAction === 'create' && step.title === 'بازکردن فرم ایجاد نقش') ||
        (wizardAction === 'edit' && step.title === 'بازکردن نقش موردنظر')
      ) ? roleFormOpened
        : (wizardAction === 'create' && step.title === 'واردکردن نام نقش')
          ? roleNameEntered
          : (wizardAction === 'edit' && step.title === 'بررسی نام و نوع نقش')
            ? roleNameEntered && roleTypeSelected
            : (wizardAction === 'create' && step.title === 'انتخاب نوع نقش')
              ? roleTypeSelected
              : (
                  (wizardAction === 'create' || wizardAction === 'edit') &&
                  step.title === 'تنظیم دسترسی‌های UI'
                )
                ? uiPermissionItems.length === 36
                : false,
      kind: 'instruction' as const,
    })),
    {
      title: 'تأیید تغییر در Zabbix',
      description: changeConfirmed
        ? changeDescription
        : 'در انتظار مشاهده تغییر واقعی در پاسخ API زبیکس هستیم.',
      done: changeConfirmed,
      kind: 'verified' as const,
    },
  ];

  const activeStep = steps.findIndex((step) => !step.done);
  const verifiedSteps = steps.filter((step) => step.kind === 'verified');
  const completedCount = verifiedSteps.filter((step) => step.done).length;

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
                راهنمای مرحله‌ای و فرم عملیاتی Zabbix در کنار راهنمای مرحله‌ای نمایش داده می‌شود.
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
                  <span>تأییدهای خودکار از Zabbix</span>
                  <b>{completedCount} از {verifiedSteps.length}</b>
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
                      {step.title === 'تنظیم دسترسی‌های UI' && uiPermissionItems.length > 0 && (
                        <ul className="role-ui-permission-list">
                          {uiPermissionItems.map((item) => (
                            <li
                              key={item.name}
                              className={item.changed ? 'is-changed' : 'is-unchanged'}
                            >
                              <span className="role-ui-permission-list__marker">
                                {item.changed ? '✓' : '–'}
                              </span>
                              <span className="role-ui-permission-list__details">
                                <span className="role-ui-permission-list__name">
                                  {item.label}
                                </span>
                                <span className="role-ui-permission-list__description">
                                  {item.description}
                                </span>
                              </span>
                              <small>
                                {item.changed ? 'تغییر کرده' : 'بدون تغییر'}
                              </small>
                            </li>
                          ))}
                        </ul>
                      )}
                      <small>
                        {step.done
                          ? 'تأییدشده از Zabbix'
                          : step.kind === 'instruction'
                            ? 'دستورالعمل اجرا'
                            : index === activeStep
                              ? 'در انتظار تأیید'
                              : 'تأییدنشده'}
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
                  title="فرم عملیاتی مدیریت Zabbix"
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
