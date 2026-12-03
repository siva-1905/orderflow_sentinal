
import { Bell, Search, Activity } from "lucide-react";

function Navbar() {
  return (
    <header className="navbar">

      <div className="search-box">
        <Search size={18} />
        <input
          type="text"
          placeholder="Search orders, incidents..."
        />
      </div>

      <div className="navbar-right">

        <div className="system-status">
          <Activity size={17} />
          <span>System Operational</span>
        </div>

        <Bell size={21} />

        <div className="profile">
          <span>AD</span>
        </div>

      </div>

    </header>
  );
}

export default Navbar;
