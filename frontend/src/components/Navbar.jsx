
import { Bell, Search, Activity } from "lucide-react";

function Navbar() {
  return (
    <header className="navbar">

      <div className="search-box">
        <Search size={18} />
        <label htmlFor="navbar-search" className="sr-only">
  Search orders and incidents
</label>
<input
  id="navbar-search"
  name="navbarSearch"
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
