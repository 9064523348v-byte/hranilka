import React from "react";
import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../shared/auth/AuthContext.jsx";

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, login } = useAuth();
  const [form, setForm] = useState({ username: "", password: "" });
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to="/files" replace />;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      await login(form);
      const destination = location.state?.from?.pathname || "/files";
      navigate(destination, { replace: true });
    } catch (requestError) {
      setError(requestError.message || "Не удалось войти");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-panel">
        <div className="login-heading">
          <p>Internal File Storage</p>
          <h1>Вход</h1>
        </div>

        <form className="login-form" onSubmit={handleSubmit}>
          <label>
            <span>Username или email</span>
            <input
              autoComplete="username"
              name="username"
              required
              value={form.username}
              onChange={(event) => setForm({ ...form, username: event.target.value })}
            />
          </label>

          <label>
            <span>Пароль</span>
            <input
              autoComplete="current-password"
              name="password"
              required
              type="password"
              value={form.password}
              onChange={(event) => setForm({ ...form, password: event.target.value })}
            />
          </label>

          {error ? <p className="form-error">{error}</p> : null}

          <button className="primary-button" disabled={isSubmitting} type="submit">
            {isSubmitting ? "Вход..." : "Войти"}
          </button>
        </form>
      </section>
    </main>
  );
}
