from pathlib import Path
from datetime import datetime
import shutil

stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
page = Path('frontend/features/vehicles/pages/VehiclesPage.tsx')
css = Path('frontend/app/fleet.css')

s = page.read_text()
c = css.read_text()

replacements = [
    (
'''          <span className="section-kicker">VEHICLE MANAGEMENT</span>
          <p>اعضای واقعی گروه ناوگان در Zabbix؛ شامل خودروهای فعال و غیرفعال</p>''',
'''          <span className="section-kicker">VEHICLE MANAGEMENT</span>
          <h2 className="vehicle-management-title">مدیریت ناوگان</h2>
          <p className="vehicle-management-description">
            اعضای واقعی گروه ناوگان در Zabbix؛ شامل خودروهای فعال و غیرفعال
          </p>'''
    ),
    (
'''          className="button button--secondary"
          onClick={() => void loadVehicles(false)}''',
'''          className="button button--secondary vehicle-management-refresh"
          onClick={() => void loadVehicles(false)}'''
    ),
    (
'''        <div><span>کل اعضا</span><strong>{vehicles.length.toLocaleString('fa-IR')}</strong></div>
        <div><span>فعال</span><strong>{activeCount.toLocaleString('fa-IR')}</strong></div>
        <div><span>غیرفعال</span><strong>{disabledCount.toLocaleString('fa-IR')}</strong></div>''',
'''        <div className="vehicle-management-stat vehicle-management-stat--total">
          <span className="vehicle-management-stat__icon" aria-hidden="true">▦</span>
          <div><span>کل اعضا</span><strong>{vehicles.length.toLocaleString('fa-IR')}</strong></div>
        </div>
        <div className="vehicle-management-stat vehicle-management-stat--active">
          <span className="vehicle-management-stat__icon" aria-hidden="true">✓</span>
          <div><span>فعال</span><strong>{activeCount.toLocaleString('fa-IR')}</strong></div>
        </div>
        <div className="vehicle-management-stat vehicle-management-stat--disabled">
          <span className="vehicle-management-stat__icon" aria-hidden="true">Ⅱ</span>
          <div><span>غیرفعال</span><strong>{disabledCount.toLocaleString('fa-IR')}</strong></div>
        </div>'''
    ),
    (
'''        <div className="vehicle-management-readonly">
          دسترسی مدیریت برای نقش فعلی فعال نیست. فهرست به‌صورت فقط‌خواندنی نمایش داده می‌شود.
        </div>''',
'''        <div className="vehicle-management-readonly">
          <span className="vehicle-management-readonly__icon" aria-hidden="true">♙</span>
          <span>دسترسی مدیریت برای نقش فعلی فعال نیست. فهرست به‌صورت فقط‌خواندنی نمایش داده می‌شود.</span>
        </div>'''
    ),
]

for old, new in replacements:
    if old not in s:
        raise SystemExit('ERROR: الگوی JSX پیدا نشد؛ تغییری اعمال نشد.')
    s = s.replace(old, new, 1)

css_block = '''
/* Refined vehicle management header and summary */
.vehicle-management-title {
  margin: 7px 0 5px;
  color: #edf5ff;
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -.3px;
}

.vehicle-management-description {
  color: #91a6bf !important;
  font-size: 11px !important;
  line-height: 1.9;
}

.vehicle-management-refresh {
  min-height: 37px;
  padding: 0 14px;
  border-color: rgba(88, 166, 255, .35);
  background: linear-gradient(135deg, rgba(38, 91, 143, .38), rgba(24, 53, 82, .8));
  color: #b9dcff;
  box-shadow: 0 4px 14px rgba(0, 0, 0, .13);
  transition: .18s ease;
}

.vehicle-management-refresh:hover:not(:disabled) {
  border-color: #58a6ff;
  background: linear-gradient(135deg, rgba(48, 112, 173, .48), rgba(28, 67, 104, .9));
  transform: translateY(-1px);
}

.vehicle-management-summary {
  gap: 13px;
  margin: 17px 0 18px;
}

.vehicle-management-summary > .vehicle-management-stat {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 13px;
  min-height: 78px;
  padding: 14px 16px;
  overflow: hidden;
  border-radius: 12px;
  background: linear-gradient(145deg, rgba(20, 38, 60, .94), rgba(13, 26, 43, .96));
  transition: transform .18s ease, border-color .18s ease;
}

.vehicle-management-summary > .vehicle-management-stat:hover {
  transform: translateY(-2px);
}

.vehicle-management-stat > div {
  display: grid;
  gap: 5px;
}

.vehicle-management-stat__icon {
  display: grid;
  place-items: center;
  flex: 0 0 39px;
  width: 39px;
  height: 39px;
  border-radius: 11px;
  font-size: 20px;
  font-weight: 800;
}

.vehicle-management-stat--total {
  border-color: rgba(88, 166, 255, .27) !important;
}
.vehicle-management-stat--total .vehicle-management-stat__icon {
  color: #79baff;
  background: rgba(88, 166, 255, .13);
}
.vehicle-management-stat--total strong { color: #9dccff; }

.vehicle-management-stat--active {
  border-color: rgba(41, 197, 138, .25) !important;
}
.vehicle-management-stat--active .vehicle-management-stat__icon {
  color: #53d7a4;
  background: rgba(41, 197, 138, .12);
}
.vehicle-management-stat--active strong { color: #70ddb4; }

.vehicle-management-stat--disabled {
  border-color: rgba(234, 183, 91, .25) !important;
}
.vehicle-management-stat--disabled .vehicle-management-stat__icon {
  color: #eabd70;
  background: rgba(234, 183, 91, .12);
}
.vehicle-management-stat--disabled strong { color: #eabd70; }

.vehicle-management-stat span:not(.vehicle-management-stat__icon) {
  color: #a6b8cd;
  font-size: 11px;
}

.vehicle-management-stat strong {
  font-size: 21px;
  line-height: 1.2;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.vehicle-management-readonly {
  display: flex;
  align-items: center;
  gap: 11px;
  margin: 0 0 17px;
  padding: 12px 15px;
  border-color: rgba(234, 183, 91, .23);
  border-radius: 10px;
  background: linear-gradient(100deg, rgba(112, 79, 29, .17), rgba(30, 37, 47, .55));
  color: #d7bd8e;
  line-height: 1.9;
}

.vehicle-management-readonly__icon {
  display: grid;
  place-items: center;
  flex: 0 0 30px;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: rgba(234, 183, 91, .12);
  color: #eabd70;
  font-size: 17px;
}

@media (max-width: 700px) {
  .vehicle-management-title { font-size: 17px; }
  .vehicle-management-summary { gap: 7px; }
  .vehicle-management-summary > .vehicle-management-stat {
    align-items: center;
    flex-direction: row;
    gap: 8px;
    min-height: 70px;
    padding: 9px;
  }
  .vehicle-management-stat__icon {
    flex-basis: 30px;
    width: 30px;
    height: 30px;
    font-size: 16px;
  }
  .vehicle-management-stat strong { font-size: 17px; }
  .vehicle-management-stat span:not(.vehicle-management-stat__icon) { font-size: 10px; }
}
'''

if '/* Refined vehicle management header and summary */' in c:
    raise SystemExit('ERROR: استایل جدید قبلاً اضافه شده است.')

shutil.copy2(page, page.with_name(page.name + f'.bak-polish-{stamp}'))
shutil.copy2(css, css.with_name(css.name + f'.bak-polish-{stamp}'))

page.write_text(s)
css.write_text(c + '\n' + css_block)

print('PASS: هدر مدیریتی و عنوان صفحه زیباتر شد.')
print('PASS: کارت‌های آماری رنگ‌بندی و آیکون گرفتند.')
print('PASS: پیام دسترسی فقط‌خواندنی بازطراحی شد.')
print('BACKUP: فایل‌های قبلی ذخیره شدند.')
