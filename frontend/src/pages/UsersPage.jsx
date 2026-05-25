import { UserPlus } from "lucide-react";
import React from "react";
import { useEffect, useState } from "react";

import { apiRequest } from "../shared/api/client.js";

const initialForm = {
  email: "",
  username: "",
  password: "",
  role: "user",
};

export function UsersPage() {
  const [users, setUsers] = useState([]);
  const [form, setForm] = useState(initialForm);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function loadUsers() {
    setError("");
    setIsLoading(true);

    try {
      const data = await apiRequest("/api/users");
      setUsers(data);
    } catch (requestError) {
      setError(requestError.message || "Не удалось загрузить пользователей");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadUsers();
  }, []);

  async function handleCreateUser(event) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const user = await apiRequest("/api/users", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setUsers((items) => [user, ...items]);
      setForm(initialForm);
      showNotice("Пользователь создан");
    } catch (requestError) {
      setError(requestError.message || "Не удалось создать пользователя");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleRoleChange(user, role) {
    setError("");

    try {
      const updatedUser = await apiRequest(`/api/users/${user.id}`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      setUsers((items) => items.map((item) => (item.id === updatedUser.id ? updatedUser : item)));
      showNotice("Роль обновлена");
    } catch (requestError) {
      setError(requestError.message || "Не удалось изменить роль");
    }
  }

  async function handleDeactivate(user) {
    const confirmed = window.confirm(`Деактивировать пользователя "${user.username}"?`);
    if (!confirmed) {
      return;
    }

    setError("");

    try {
      const updatedUser = await apiRequest(`/api/users/${user.id}/deactivate`, {
        method: "PATCH",
      });
      setUsers((items) => items.map((item) => (item.id === updatedUser.id ? updatedUser : item)));
      showNotice("Пользователь деактивирован");
    } catch (requestError) {
      setError(requestError.message || "Не удалось деактивировать пользователя");
    }
  }

  function showNotice(message) {
    setNotice(message);
    window.setTimeout(() => setNotice(""), 2500);
  }

  return (
    <main className="content">
      <div className="content-header">
        <div>
          <h1>Пользователи</h1>
          <p>Создание, роли и доступ к системе.</p>
        </div>
      </div>

      {notice ? <div className="success-banner">{notice}</div> : null}
      {error ? <div className="error-banner">{error}</div> : null}

      <section className="management-grid">
        <form className="create-user-panel" onSubmit={handleCreateUser}>
          <h2>Создать пользователя</h2>
          <label>
            <span>Email</span>
            <input
              required
              type="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
            />
          </label>
          <label>
            <span>Username</span>
            <input
              required
              minLength={3}
              value={form.username}
              onChange={(event) => setForm({ ...form, username: event.target.value })}
            />
          </label>
          <label>
            <span>Пароль</span>
            <input
              required
              minLength={8}
              type="password"
              value={form.password}
              onChange={(event) => setForm({ ...form, password: event.target.value })}
            />
          </label>
          <label>
            <span>Роль</span>
            <select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>
              <option value="user">user</option>
              <option value="admin">admin</option>
            </select>
          </label>
          <button className="primary-button compact" disabled={isSubmitting} type="submit">
            <UserPlus size={18} />
            <span>{isSubmitting ? "Создание..." : "Создать"}</span>
          </button>
        </form>

        <section className="table-surface users-table">
          {isLoading ? <div className="screen-state">Загрузка пользователей...</div> : null}
          {!isLoading && users.length === 0 ? <div className="empty-state">Пользователей пока нет.</div> : null}
          {users.length > 0 ? (
            <table>
              <thead>
                <tr>
                  <th>Пользователь</th>
                  <th>Роль</th>
                  <th>Статус</th>
                  <th>Создан</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.id}>
                    <td>
                      <div className="user-cell">
                        <strong>{user.username}</strong>
                        <span>{user.email}</span>
                      </div>
                    </td>
                    <td>
                      <select
                        className="inline-select"
                        disabled={!user.is_active}
                        value={user.role}
                        onChange={(event) => handleRoleChange(user, event.target.value)}
                      >
                        <option value="user">user</option>
                        <option value="admin">admin</option>
                      </select>
                    </td>
                    <td>
                      <span className={user.is_active ? "status-pill active" : "status-pill inactive"}>
                        {user.is_active ? "active" : "inactive"}
                      </span>
                    </td>
                    <td>{new Date(user.created_at).toLocaleString()}</td>
                    <td>
                      <button
                        className="secondary-button"
                        disabled={!user.is_active}
                        type="button"
                        onClick={() => handleDeactivate(user)}
                      >
                        Деактивировать
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : null}
        </section>
      </section>
    </main>
  );
}
