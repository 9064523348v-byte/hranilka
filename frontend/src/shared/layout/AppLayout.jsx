import { LogOut, UserCircle } from "lucide-react";
import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext.jsx";

export function AppLayout() {
  const navigate = useNavigate();
  const { logout, user } = useAuth();

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-frame">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">FS</span>
          <span>File Storage</span>
        </div>
        <nav className="nav-list">
          <NavLink to="/files">Файлы</NavLink>
          {user?.role === "admin" ? <NavLink to="/users">Пользователи</NavLink> : null}
        </nav>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="user-chip">
            <UserCircle size={20} />
            <span>{user?.username || user?.email}</span>
          </div>
          <button className="icon-button" type="button" onClick={handleLogout} aria-label="Выйти">
            <LogOut size={18} />
          </button>
        </header>

        <Outlet />
      </div>
    </div>
  );
}
