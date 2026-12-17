import {
  LayoutDashboard, Upload, Users, ShieldCheck, ClipboardList, FileBarChart,
  History, Briefcase, SlidersHorizontal
} from 'lucide-react'
import type { PageKey } from '../../types/audit'

const items: { key: PageKey; label: string; icon: typeof LayoutDashboard }[] = [
 { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
 { key: 'upload', label: 'Upload Files', icon: Upload },
 { key: 'employees', label: 'Employee Audit Result', icon: Users },
 { key: 'deprovisioning', label: 'Account Deprovisioning', icon: ShieldCheck },
 { key: 'evidence', label: 'Evidence & Findings', icon: ClipboardList },
 { key: 'reports', label: 'Reports', icon: FileBarChart },
 { key: 'history', label: 'Audit History', icon: History },
 { key: 'engagements', label: 'Engagement Result', icon: Briefcase },
 { key: 'policy', label: 'Company Policy', icon: SlidersHorizontal },
]

export default function Sidebar({
  activePage, onNavigate,
}: { activePage: PageKey; onNavigate: (page: PageKey) => void }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark"><ShieldCheck size={21} /></div>
        <div><strong>IT General Controls (ITGC)</strong>
        <span>Identity Access Management</span></div>
      </div>
    
      <nav>
        {items.map(({ key, label, icon: Icon }) => (
          <button key={key} className={`nav-item ${activePage === key ? 'active' : ''}`} onClick={() => onNavigate(key)}>
            <Icon size={18} /><span>{label}</span>
          </button>
        ))}
      </nav>
   
    </aside>
  )
}
