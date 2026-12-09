import { useCallback, useEffect, useState } from 'react';
import { PageHeader } from '../../../shared/components/PageHeader';
import { ConfirmDialog } from '../../../shared/components/ConfirmDialog';
import type { ApiClient } from '../../../shared/types/api-client';

interface ZabbixRole {
  roleid: string | number;
  name: string;
  type: string | number;
  readonly?: boolean | number | string;
  rules?: Record<string, unknown>;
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

interface DeleteDialogState {
  role: ZabbixRole;
  anchorPoint: { x: number; y: number };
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

type NativeRules = Record<string, unknown>;
type RuleEntry = Record<string, unknown>;

function ruleObject(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function ruleEntries(value: unknown): RuleEntry[] {
  return Array.isArray(value)
    ? value.filter((item): item is RuleEntry =>
        Boolean(item) && typeof item === 'object' && !Array.isArray(item)
      )
    : [];
}

function ruleEnabled(value: unknown): boolean {
  return String(value) === '1';
}

function ruleFlag(value: boolean): string {
  return value ? '1' : '0';
}

interface RoleRulesEditorProps {
  value: NativeRules;
  onChange: (value: NativeRules) => void;
  disabled: boolean;
}

function RoleRulesEditor({
  value,
  onChange,
  disabled,
}: RoleRulesEditorProps) {
  const uiEntries = ruleEntries(value.ui);
  const moduleEntries = ruleEntries(value.modules);
  const actionEntries = ruleEntries(value.actions);
  const apiEntries = Array.isArray(value.api)
    ? value.api.filter((item): item is string => typeof item === 'string')
    : [];

  const services = ruleObject(value.services);
  const readServices = ruleObject(services.read);
  const writeServices = ruleObject(services.write);
  const readTag = ruleObject(readServices.tag);
  const writeTag = ruleObject(writeServices.tag);

  const [readListText, setReadListText] = useState(
    JSON.stringify(readServices.list ?? [], null, 2)
  );
  const [writeListText, setWriteListText] = useState(
    JSON.stringify(writeServices.list ?? [], null, 2)
  );
  const [readListError, setReadListError] = useState('');
  const [writeListError, setWriteListError] = useState('');

  useEffect(() => {
    setReadListText(JSON.stringify(readServices.list ?? [], null, 2));
    setWriteListText(JSON.stringify(writeServices.list ?? [], null, 2));
  }, [value]);

  function updateRoot(key: string, next: unknown) {
    onChange({ ...value, [key]: next });
  }

  function updateEntryStatus(
    section: 'ui' | 'modules' | 'actions',
    index: number,
    enabled: boolean
  ) {
    const current = Array.isArray(value[section]) ? [...value[section] as unknown[]] : [];
    const entry = ruleObject(current[index]);
    current[index] = { ...entry, status: ruleFlag(enabled) };
    updateRoot(section, current);
  }

  function updateService(
    section: 'read' | 'write',
    key: string,
    next: unknown
  ) {
    const currentServices = ruleObject(value.services);
    const currentSection = ruleObject(currentServices[section]);

    onChange({
      ...value,
      services: {
        ...currentServices,
        [section]: {
          ...currentSection,
          [key]: next,
        },
      },
    });
  }

  function saveServiceList(section: 'read' | 'write') {
    const text = section === 'read' ? readListText : writeListText;
    try {
      const parsed: unknown = JSON.parse(text);
      if (!Array.isArray(parsed)) throw new Error();

      updateService(section, 'list', parsed);
      if (section === 'read') setReadListError('');
      else setWriteListError('');
    } catch {
      if (section === 'read') {
        setReadListError('مقدار باید یک آرایه JSON معتبر باشد.');
      } else {
        setWriteListError('مقدار باید یک آرایه JSON معتبر باشد.');
      }
    }
  }

  return (
    <div className="role-rules-editor">
      <section className="role-rules-section">
        <h4>۱. دسترسی به رابط کاربری</h4>
        <label className="role-rule-default">
          <input
            type="checkbox"
            checked={ruleEnabled(value['ui.default_access'])}
            disabled={disabled}
            onChange={(event) => updateRoot('ui.default_access', ruleFlag(event.target.checked))}
          />
          دسترسی پیش‌فرض به بخش‌های رابط کاربری
        </label>
        <div className="role-rule-grid">
          {uiEntries.map((entry, index) => (
            <label className="role-rule-toggle" key={`${String(entry.name)}-${index}`}>
              <input
                type="checkbox"
                checked={ruleEnabled(entry.status)}
                disabled={disabled}
                onChange={(event) => updateEntryStatus('ui', index, event.target.checked)}
              />
              <span>{String(entry.name ?? `UI ${index + 1}`)}</span>
            </label>
          ))}
        </div>
      </section>

      <section className="role-rules-section">
        <h4>۲. دسترسی به سرویس‌ها</h4>
        <div className="role-rules-columns">
          {(['read', 'write'] as const).map((section) => {
            const config = section === 'read' ? readServices : writeServices;
            const tag = section === 'read' ? readTag : writeTag;
            const listText = section === 'read' ? readListText : writeListText;
            const listError = section === 'read' ? readListError : writeListError;

            return (
              <div className="role-service-editor" key={section}>
                <h5>{section === 'read' ? 'خواندن سرویس‌ها' : 'نوشتن سرویس‌ها'}</h5>
                <label className="role-field">
                  <span>محدوده دسترسی</span>
                  <select
                    value={String(config.mode ?? '0')}
                    disabled={disabled}
                    onChange={(event) => updateService(section, 'mode', event.target.value)}
                  >
                    <option value="0">سرویس‌های انتخاب‌شده</option>
                    <option value="1">همه سرویس‌ها</option>
                  </select>
                </label>
                <div className="role-service-tag-fields">
                  <label className="role-field">
                    <span>Tag</span>
                    <input
                      value={String(tag.tag ?? '')}
                      disabled={disabled}
                      onChange={(event) => updateService(section, 'tag', {
                        ...tag,
                        tag: event.target.value,
                      })}
                    />
                  </label>
                  <label className="role-field">
                    <span>مقدار Tag</span>
                    <input
                      value={String(tag.value ?? '')}
                      disabled={disabled}
                      onChange={(event) => updateService(section, 'tag', {
                        ...tag,
                        value: event.target.value,
                      })}
                    />
                  </label>
                </div>
                <label className="role-field">
                  <span>فهرست سرویس‌های انتخاب‌شده (JSON)</span>
                  <textarea
                    rows={5}
                    dir="ltr"
                    spellCheck={false}
                    value={listText}
                    disabled={disabled}
                    onChange={(event) => {
                      if (section === 'read') setReadListText(event.target.value);
                      else setWriteListText(event.target.value);
                    }}
                    onBlur={() => saveServiceList(section)}
                  />
                  {listError && <small className="role-rule-error">{listError}</small>}
                </label>
              </div>
            );
          })}
        </div>
      </section>

      <section className="role-rules-section">
        <h4>۳. دسترسی به ماژول‌ها</h4>
        <label className="role-rule-default">
          <input
            type="checkbox"
            checked={ruleEnabled(value['modules.default_access'])}
            disabled={disabled}
            onChange={(event) => updateRoot('modules.default_access', ruleFlag(event.target.checked))}
          />
          دسترسی پیش‌فرض به ماژول‌ها
        </label>
        <div className="role-rule-grid">
          {moduleEntries.map((entry, index) => (
            <label className="role-rule-toggle" key={`${String(entry.moduleid)}-${index}`}>
              <input
                type="checkbox"
                checked={ruleEnabled(entry.status)}
                disabled={disabled}
                onChange={(event) => updateEntryStatus('modules', index, event.target.checked)}
              />
              <span>ماژول {String(entry.moduleid ?? index + 1)}</span>
            </label>
          ))}
        </div>
      </section>

      <section className="role-rules-section">
        <h4>۴. دسترسی API</h4>
        <label className="role-rule-default">
          <input
            type="checkbox"
            checked={ruleEnabled(value['api.access'])}
            disabled={disabled}
            onChange={(event) => updateRoot('api.access', ruleFlag(event.target.checked))}
          />
          فعال‌سازی دسترسی API
        </label>
        <label className="role-field">
          <span>حالت فهرست API</span>
          <select
            value={String(value['api.mode'] ?? '0')}
            disabled={disabled}
            onChange={(event) => updateRoot('api.mode', event.target.value)}
          >
            <option value="0">مسدودکردن متدهای فهرست‌شده</option>
            <option value="1">مجازکردن فقط متدهای فهرست‌شده</option>
          </select>
        </label>
        <label className="role-field">
          <span>متدهای API (هر متد در یک خط)</span>
          <textarea
            rows={5}
            dir="ltr"
            spellCheck={false}
            disabled={disabled}
            value={apiEntries.join('\n')}
            onChange={(event) => updateRoot(
              'api',
              event.target.value.split('\n').map((item) => item.trim()).filter(Boolean)
            )}
          />
        </label>
      </section>

      <section className="role-rules-section">
        <h4>۵. مجوز عملیات</h4>
        <label className="role-rule-default">
          <input
            type="checkbox"
            checked={ruleEnabled(value['actions.default_access'])}
            disabled={disabled}
            onChange={(event) => updateRoot('actions.default_access', ruleFlag(event.target.checked))}
          />
          دسترسی پیش‌فرض به عملیات
        </label>
        <div className="role-rule-grid">
          {actionEntries.map((entry, index) => (
            <label className="role-rule-toggle" key={`${String(entry.name)}-${index}`}>
              <input
                type="checkbox"
                checked={ruleEnabled(entry.status)}
                disabled={disabled}
                onChange={(event) => updateEntryStatus('actions', index, event.target.checked)}
              />
              <span>{String(entry.name ?? `Action ${index + 1}`)}</span>
            </label>
          ))}
        </div>
      </section>
    </div>
  );
}

export function RoleManagementPage({
  client,
  onMenuClick,
  initialData,
}: RoleManagementPageProps) {
  const [roles, setRoles] = useState<ZabbixRole[]>(initialData.roles);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [formOpen, setFormOpen] = useState(false);
  const [editingRole, setEditingRole] = useState<ZabbixRole | null>(null);
  const [roleName, setRoleName] = useState('');
  const [roleType, setRoleType] = useState('1');
  const [rulesDraft, setRulesDraft] = useState<NativeRules>({});
  const [deleteDialog, setDeleteDialog] = useState<DeleteDialogState | null>(null);
  const [deleting, setDeleting] = useState(false);

  const canManageRoles = initialData.can_manage_roles === true;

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
  }, [initialData]);

  function openCreateForm() {
    setEditingRole(null);
    setRoleName('');
    setRoleType('1');
    setRulesDraft({});
    setError('');
    setFormOpen(true);
  }

  function openEditForm(role: ZabbixRole) {
    if (isReadOnly(role.readonly)) return;
    setEditingRole(role);
    setRoleName(role.name);
    setRoleType(String(role.type));
    setRulesDraft(role.rules ?? {});
    setError('');
    setFormOpen(true);
  }

  function closeForm() {
    if (saving) return;
    setFormOpen(false);
    setEditingRole(null);
  }

  async function saveRole(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canManageRoles || saving) return;

    const name = roleName.trim();
    if (!name) {
      setError('نام نقش را وارد کنید.');
      return;
    }

    setSaving(true);
    setError('');

    try {
      const path = editingRole
        ? `/api/management/roles/${editingRole.roleid}`
        : '/api/management/roles';

      await client.post(path, {
        name,
        type: Number(roleType),
        ...(editingRole ? { rules: rulesDraft } : {}),
      });
      setFormOpen(false);
      setEditingRole(null);
      await loadRoles();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ذخیره نقش ناموفق بود.');
    } finally {
      setSaving(false);
    }
  }

  async function deleteRole() {
    if (!deleteDialog || deleting || !canManageRoles) return;

    setDeleting(true);
    setError('');

    try {
      await client.delete(`/api/management/roles/${deleteDialog.role.roleid}`);
      setDeleteDialog(null);
      await loadRoles();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'حذف نقش ناموفق بود.');
    } finally {
      setDeleting(false);
    }
  }

  return (
    <>
      <PageHeader
        title="مدیریت نقش‌ها"
        subtitle="مدیریت نقش‌های بومی و سطح دسترسی تعریف‌شده در Zabbix"
        showRefresh
        refreshing={refreshing}
        disabled={loading || saving || deleting}
        onRefresh={() => void loadRoles()}
        onMenuClick={onMenuClick}
      />

      <section className="content-panel role-management">
        <div className="section-heading">
          <div>
            <span className="section-kicker">USER MANAGEMENT</span>
            <h2>نقش‌های سامانه</h2>
            <p>منبع اطلاعات و تنظیمات نقش‌ها، خود Zabbix است.</p>
          </div>

          <div className="role-toolbar">
            <span className="role-count">{roles.length} نقش</span>
            {canManageRoles && (
              <button type="button" className="role-primary-button" onClick={openCreateForm}>
                + ایجاد نقش
              </button>
            )}
          </div>
        </div>

        {formOpen && (
          <form className="role-form" onSubmit={saveRole}>
            <div className="role-form__heading">
              <h3>{editingRole ? 'ویرایش نقش' : 'ایجاد نقش جدید'}</h3>
              <button type="button" className="role-form__close" onClick={closeForm} disabled={saving}>
                بستن
              </button>
            </div>

            <label className="role-field">
              <span>نام نقش</span>
              <input
                value={roleName}
                onChange={(event) => setRoleName(event.target.value)}
                maxLength={255}
                required
                autoFocus
                placeholder="نام نقش را وارد کنید"
              />
            </label>

            <label className="role-field">
              <span>نوع نقش</span>
              <select value={roleType} onChange={(event) => setRoleType(event.target.value)}>
                <option value="1">کاربر (User)</option>
                <option value="2">مدیر (Admin)</option>
                <option value="3">مدیر ارشد (Super Admin)</option>
              </select>
            </label>

            {editingRole && (
              <>
                <h3 className="role-rules-title">تنظیمات دسترسی نقش</h3>
                <RoleRulesEditor
                  value={rulesDraft}
                  onChange={setRulesDraft}
                  disabled={saving}
                />
              </>
            )}

            <p className="role-form__hint">
              تغییر نام یا نوع نقش، به‌تنهایی قوانین دسترسی موجود را تغییر نمی‌دهد.
              نقش جدید ابتدا با تنظیمات پیش‌فرض Zabbix ساخته می‌شود.
            </p>

            <div className="role-form__actions">
              <button type="button" className="role-secondary-button" onClick={closeForm} disabled={saving}>
                انصراف
              </button>
              <button type="submit" className="role-primary-button" disabled={saving}>
                {saving ? 'در حال ذخیره...' : editingRole ? 'ذخیره تغییرات' : 'ایجاد نقش'}
              </button>
            </div>
          </form>
        )}

        {error && <div className="health-notice danger" role="alert">{error}</div>}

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
                  {canManageRoles && <th>عملیات</th>}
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
                        {isReadOnly(role.readonly) ? 'سیستمی' : 'قابل ویرایش'}
                      </span>
                    </td>
                    {canManageRoles && (
                      <td>
                        {isReadOnly(role.readonly) ? (
                          <span className="role-system-label">غیرقابل تغییر</span>
                        ) : (
                          <div className="role-row-actions">
                            <button
                              type="button"
                              className="role-action-button"
                              onClick={() => openEditForm(role)}
                            >
                              ویرایش
                            </button>
                            <button
                              type="button"
                              className="role-action-button role-action-button--danger"
                              onClick={(event) => setDeleteDialog({
                                role,
                                anchorPoint: { x: event.clientX, y: event.clientY },
                              })}
                            >
                              حذف
                            </button>
                          </div>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={deleteDialog !== null}
        title="حذف نقش"
        description={
          deleteDialog
            ? <>آیا از حذف نقش <strong>{deleteDialog.role.name}</strong> اطمینان دارید؟</>
            : ''
        }
        details="این عملیات از طریق API رسمی Zabbix انجام می‌شود. اگر نقش قابل حذف نباشد یا به کاربران تخصیص داشته باشد، Zabbix عملیات را رد می‌کند."
        confirmLabel="حذف نقش"
        cancelLabel="انصراف"
        tone="danger"
        placement="click"
        anchorPoint={deleteDialog?.anchorPoint}
        busy={deleting}
        onConfirm={deleteRole}
        onCancel={() => {
          if (!deleting) setDeleteDialog(null);
        }}
      />
    </>
  );
}
