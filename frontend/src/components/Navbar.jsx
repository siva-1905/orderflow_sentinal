
import {
  Bell,
  Search,
  Activity,
  UserRound
} from "lucide-react";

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

        <button
          className="notification-button"
          type="button"
          aria-label="Notifications"
        >
          <Bell size={20} />
        </button>

        <button
          className="profile"
          type="button"
          aria-label="User profile"
        >
          <UserRound size={19} />
        </button>

      </div>

    </header>
  );
}

export default Navbar;
