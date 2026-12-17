import { Children, Fragment, isValidElement, useState, type ReactElement, type ReactNode } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'

type DataTableProps = {
  headers: string[]
  children: ReactNode

  searchable?: boolean

  sortable?: boolean
  
  unsortableHeaders?: string[]
}

type SortState = { column: number; direction: 'asc' | 'desc' } | null
function rowText(node: ReactNode): string {
  if (node === null || node === undefined || typeof node === 'boolean') return ''
  if (typeof node === 'string' || typeof node === 'number') return String(node)
  if (Array.isArray(node)) return node.map(rowText).join(' ')
  if (isValidElement<{ children?: ReactNode; status?: unknown }>(node)) {
    const { children, status } = node.props
    return `${status === undefined ? '' : String(status)} ${rowText(children)}`
  }
  return ''
}


function mainRow(node: ReactNode): ReactElement<{ children?: ReactNode }> | null {
  if (!isValidElement<{ children?: ReactNode }>(node)) return null
  if (node.type === Fragment) {
    const first = Children.toArray(node.props.children).find(isValidElement)
    return first ? mainRow(first) : null
  }
  return node
}

function cellText(row: ReactNode, column: number): string {
  const tr = mainRow(row)
  if (!tr) return ''
  const cells = Children.toArray(tr.props.children)
  return rowText(cells[column]).replace(/\s+/g, ' ').trim()
}

const isEmptyValue = (value: string) =>
  value === '' || value === '-' || value === 'N/A' || value === 'Not evidenced' || value === 'Not available'

function compareText(a: string, b: string, direction: 'asc' | 'desc') {
  const aEmpty = isEmptyValue(a)
  const bEmpty = isEmptyValue(b)
  if (aEmpty || bEmpty) return aEmpty === bEmpty ? 0 : aEmpty ? 1 : -1

  const result = a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' })
  return direction === 'asc' ? result : -result
}

export default function DataTable({
  headers,
  children,
  searchable = false,
  sortable = true,
  unsortableHeaders = []
}: DataTableProps) {
  const [pageSize, setPageSize] = useState(5)
  const [currentPage, setCurrentPage] = useState(1)
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<SortState>(null)

  const allRows = Children.toArray(children)
  const query = search.trim().toLowerCase()

  const filteredRows = query
    ? allRows.filter(row => rowText(row).toLowerCase().includes(query))
    : allRows

 
  const rows = sort
    ? [...filteredRows].sort((a, b) =>
        compareText(cellText(a, sort.column), cellText(b, sort.column), sort.direction)
      )
    : filteredRows

  const totalRows = rows.length
  const totalPages = Math.max(1, Math.ceil(totalRows / pageSize))

  const safePage = Math.min(currentPage, totalPages)
  const startIndex = (safePage - 1) * pageSize
  const endIndex = Math.min(startIndex + pageSize, totalRows)

  const visibleRows = rows.slice(startIndex, endIndex)

  function changePageSize(value: number) {
    setPageSize(value)
    setCurrentPage(1)
  }

  const canSort = (header: string) => sortable && !unsortableHeaders.includes(header)

  
  function changeSort(column: number) {
    setSort(current => {
      if (!current || current.column !== column) return { column, direction: 'asc' }
      if (current.direction === 'asc') return { column, direction: 'desc' }
      return null
    })
    setCurrentPage(1)
  }

  return (
    <div className="table-wrap">
      {searchable && (
        <div className="table-search">
          <input
            type="search"
            value={search}
            placeholder="Search name, ID, system, status..."
            onChange={event => {
              setSearch(event.target.value)
              setCurrentPage(1)
            }}
            aria-label="Search table"
          />
          {query && <span>{rows.length} of {allRows.length} records</span>}
        </div>
      )}

      <table>
        <thead>
          <tr>
            {headers.map((header, column) => {
              if (!canSort(header)) return <th key={header}>{header}</th>

              const active = sort?.column === column
              const SortIcon = !active ? ArrowUpDown : sort.direction === 'asc' ? ArrowUp : ArrowDown

              return (
                <th
                  key={header}
                  aria-sort={active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
                >
                  <button
                    type="button"
                    className={`sort-header${active ? ' sort-active' : ''}`}
                    onClick={() => changeSort(column)}
                  >
                    {header}
                    <SortIcon size={13} aria-hidden="true" />
                  </button>
                </th>
              )
            })}
          </tr>
        </thead>

        <tbody>
          {totalRows > 0 ? (
            visibleRows
          ) : (
            <tr>
              <td colSpan={headers.length} className="empty-table">
                {query ? 'No matching records' : 'No records found'}
              </td>
            </tr>
          )}
        </tbody>
      </table>

      {totalRows > 0 && (
        <div className="pagination">
          <div className="pagination-info">
            <span>
              Showing {startIndex + 1}–{endIndex} of {totalRows} records
            </span>

            <label>
              Rows per page:
              <select
                value={pageSize}
                onChange={event =>
                  changePageSize(Number(event.target.value))
                }
              >
                <option value={5}>5</option>
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
                <option value={200}>200</option>
              </select>
            </label>
          </div>

          <div className="pagination-actions">
            <button
              type="button"
              onClick={() => setCurrentPage(safePage - 1)}
              disabled={safePage === 1}
            >
              Previous
            </button>

            <span>
              Page {safePage} of {totalPages}
            </span>

            <button
              type="button"
              onClick={() => setCurrentPage(safePage + 1)}
              disabled={safePage === totalPages}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}