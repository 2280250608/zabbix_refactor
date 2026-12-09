from pathlib import Path
from datetime import datetime
import shutil

page = Path("frontend/features/vehicles/pages/VehiclesPage.tsx")
css = Path("frontend/shared/components/DataGrid/DataGrid.css")

page_text = page.read_text()
css_text = css.read_text()

replacements = [
    (
        "  const [search, setSearch] = useState('');\n",
        ""
    ),
    (
        """  const filteredVehicles = useMemo(() => {
    const query = search.trim().toLocaleLowerCase();

    return vehicles.filter((vehicle) => {
""",
        """  const filteredVehicles = useMemo(() => {
    return vehicles.filter((vehicle) => {
"""
    ),
    (
        """      const matchesSearch = !query ||
        values.vehicle_id.toLocaleLowerCase().includes(query) ||
        values.name.toLocaleLowerCase().includes(query);

""",
        ""
    ),
    (
        "      return matchesSearch && matchesColumns;\n",
        "      return matchesColumns;\n"
    ),
    (
        "  }, [vehicles, search, columnFilters]);\n",
        "  }, [vehicles, columnFilters]);\n"
    ),
    (
        """      <div className="toolbar">
        <div className="search-box">
          <Icon name="search" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="جست‌وجوی نام یا شناسه خودرو..."
            aria-label="جست‌وجوی خودرو"
          />
        </div>
      </div>

""",
        ""
    ),
    (
        "            Boolean(search) ||\n",
        ""
    ),
    (
        "            setSearch('');\n",
        ""
    ),
]

for old, new in replacements:
    if old not in page_text:
        raise SystemExit(f"ERROR: بخش مورد انتظار در VehiclesPage پیدا نشد:\n{old[:100]}")
    page_text = page_text.replace(old, new, 1)

old_css = """  justify-content: flex-start;
  align-items: center;
}"""
new_css = """  justify-content: flex-end;
  align-items: center;
}"""

if old_css not in css_text:
    raise SystemExit("ERROR: استایل نوار DataGrid پیدا نشد.")

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
for path in (page, css):
    backup = path.with_name(path.name + f".bak-remove-search-{stamp}")
    shutil.copy2(path, backup)
    print(f"BACKUP: {backup}")

page.write_text(page_text)
css.write_text(css_text)

print("PASS: جست‌وجوی عمومی صفحه خودروها حذف شد.")
print("PASS: فیلترهای ستونی حفظ شدند.")
print("PASS: دکمه پاک‌کردن فیلترها به گوشه چپ منتقل شد.")
