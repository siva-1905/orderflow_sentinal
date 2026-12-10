
import {
  LayoutDashboard,
  ShoppingCart,
  AlertTriangle,
  BrainCircuit,
  RefreshCw,
  Settings,
  ShieldCheck,
  FlaskConical
} from "lucide-react";

import { NavLink } from "react-router-dom";

const menuItems = [
  {
    name: "Overview",
    path: "/",
    icon: LayoutDashboard
  },
  {
    name: "Orders",
    path: "/orders",
    icon: ShoppingCart
  },
  {
    name: "Incidents",
    path: "/incidents",
    icon: AlertTriangle
  },
  {
    name: "Scenario Lab",
    path: "/scenarios",
    icon: FlaskConical
  },
  {
    name: "AI Diagnosis",
    path: "/diagnosis",
    icon: BrainCircuit
  },
  {
    name: "Recovery",
    path: "/recovery",
    icon: RefreshCw
  }
];

function Sidebar() {
  return (
    <aside className="sidebar">

      <div className="logo">
        <ShieldCheck size={30} />
        <div>
          <h2>OrderFlow</h2>
          <span>SENTINEL</span>
        </div>
      </div>

      <p className="menu-heading">MAIN MENU</p>

      <nav>
        {menuItems.map((item) => {
          const Icon = item.icon;

          return (
            <NavLink
              key={item.name}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                isActive ? "nav-item active" : "nav-item"
              }
            >
              <Icon size={19} />
              <span>{item.name}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-bottom">
        <Settings size={18} />
        <span>Settings</span>
      </div>

    </aside>
  );
}

export default Sidebar;
