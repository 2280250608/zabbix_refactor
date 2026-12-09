from pathlib import Path
from datetime import datetime
import shutil
import sys

root = Path("/opt/zabbix-monitoring-2")
page = root / "frontend/features/vehicles/pages/VehiclesPage.tsx"
css = root / "frontend/app/fleet.css"
component_dir = root / "frontend/shared/components/DataGrid"
component = component_dir / "ColumnFilter.tsx"
component_css = component_dir / "DataGrid.css"
index = component_dir / "index.ts"

ts = page.read_text()
styles = css.read_text()

start = ts.find("function ExcelColumnFilter(")
end = ts.find("\nexport function VehiclesPage()", start)

css_start = styles.find(".excel-filter {")
css_end_marker = ".excel-filter__close {\n  justify-self: start;\n}"
css_end = styles.find(css_end_marker, css_start)

if component.exists():
    sys.exit("ERROR: ColumnFilter.tsx already exists; refusing duplicate patch.")

if start < 0 or end < 0:
    sys.exit("ERROR: ExcelColumnFilter component boundaries not found.")

if css_start < 0 or css_end < 0:
    sys.exit("ERROR: Excel filter CSS boundaries not found.")

if "import { ColumnFilter }" in ts:
    sys.exit("ERROR: ColumnFilter import already exists; refusing duplicate patch.")

component_source = ts[start:end].strip()
component_source = component_source.replace(
    "function ExcelColumnFilter(",
    "export function ColumnFilter(",
    1
)

new_component = (
    "import { useState } from 'react';\n"
    "import './DataGrid.css';\n\n"
    + component_source
    + "\n"
)

new_css = styles[css_start:css_end + len(css_end_marker)] + "\n"

new_ts = ts[:start] + ts[end:]
new_ts = new_ts.replace(
    "import { Icon } from '../../../shared/components/Icon';",
    "import { Icon } from '../../../shared/components/Icon';\n"
    "import { ColumnFilter } from '../../../shared/components/DataGrid';",
    1
)
new_ts = new_ts.replace("<ExcelColumnFilter ", "<ColumnFilter ")

new_styles = styles[:css_start] + styles[css_end + len(css_end_marker):]

component_dir.mkdir(parents=True, exist_ok=True)

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
for path in (page, css):
    backup = path.with_name(path.name + f".bak-column-filter-{stamp}")
    shutil.copy2(path, backup)
    print(f"BACKUP: {backup}")

component.write_text(new_component)
component_css.write_text(new_css)
index.write_text("export { ColumnFilter } from './ColumnFilter';\n")
page.write_text(new_ts)
css.write_text(new_styles)

print("PASS: ExcelColumnFilter extracted to shared DataGrid/ColumnFilter.")
print("PASS: VehiclesPage now uses the shared ColumnFilter.")
print("PASS: Filter CSS moved to DataGrid.css.")
