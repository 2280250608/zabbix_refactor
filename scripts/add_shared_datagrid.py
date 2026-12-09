from pathlib import Path
from datetime import datetime
import shutil
import sys

root = Path("frontend")
page = root / "features/vehicles/pages/VehiclesPage.tsx"
index = root / "shared/components/DataGrid/index.ts"
css = root / "shared/components/DataGrid/DataGrid.css"
component = root / "shared/components/DataGrid/DataGrid.tsx"

ts = page.read_text()
idx = index.read_text()
styles = css.read_text()

old_open = '<div className="vehicle-table-wrap">'
old_close = """          </table>
        </div>
      ) : ("""

if component.exists():
    sys.exit("ERROR: DataGrid.tsx already exists; inspect before retrying.")

if "import { DataGrid }" in ts:
    sys.exit("ERROR: DataGrid import already exists.")

if old_open not in ts or old_close not in ts:
    sys.exit("ERROR: Vehicle table wrapper boundaries not found.")

if "export { ColumnFilter } from './ColumnFilter';" not in idx:
    sys.exit("ERROR: Unexpected DataGrid index.ts content.")

new_component = """import type { ReactNode } from 'react';

interface DataGridProps {
  children: ReactNode;
  hasActiveFilters: boolean;
  onClearFilters: () => void;
}

export function DataGrid({
  children,
  hasActiveFilters,
  onClearFilters,
}: DataGridProps) {
  return (
    <section className="data-grid">
      <div className="data-grid__toolbar">
        <button
          type="button"
          className="data-grid__clear-filters"
          onClick={onClearFilters}
          disabled={!hasActiveFilters}
        >
          پاک کردن همه فیلترها
        </button>
      </div>
      <div className="vehicle-table-wrap">
        {children}
      </div>
    </section>
  );
}
"""

new_page = ts.replace(
    "import { ColumnFilter } from '../../../shared/components/DataGrid';",
    "import { ColumnFilter, DataGrid } from '../../../shared/components/DataGrid';",
    1
)

new_page = new_page.replace(
    old_open,
    """<DataGrid
          hasActiveFilters={
            Boolean(search) ||
            Object.values(columnFilters).some((values) => values.length > 0)
          }
          onClearFilters={() => {
            setSearch('');
            setColumnFilters({
              vehicle_id: [],
              name: [],
              host_id: [],
              enabled: [],
            });
          }}
        >""",
    1
)

new_page = new_page.replace(
    old_close,
    """          </table>
        </DataGrid>
      ) : (""",
    1
)

new_index = idx.rstrip() + "\nexport { DataGrid } from './DataGrid';\n"

new_css = styles + """

.data-grid {
  display: grid;
  gap: 9px;
  min-width: 0;
}

.data-grid__toolbar {
  display: flex;
  justify-content: flex-start;
  align-items: center;
}

.data-grid__clear-filters {
  padding: 6px 11px;
  color: #9bcaff;
  background: #1b3551;
  border: 1px solid #34516f;
  border-radius: 6px;
  cursor: pointer;
  font: inherit;
  font-size: 10px;
  transition: background .15s ease, border-color .15s ease;
}

.data-grid__clear-filters:hover:not(:disabled) {
  background: #244668;
  border-color: #58a6ff;
}

.data-grid__clear-filters:disabled {
  opacity: .45;
  cursor: not-allowed;
}
"""

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
for path in (page, index, css):
    backup = path.with_name(path.name + ".bak-shared-grid-" + stamp)
    shutil.copy2(path, backup)
    print(f"BACKUP: {backup}")

component.write_text(new_component)
page.write_text(new_page)
index.write_text(new_index)
css.write_text(new_css)

print("PASS: Shared DataGrid component created.")
print("PASS: Clear-all-filters button is now part of DataGrid.")
print("PASS: VehiclesPage connected to shared DataGrid.")
