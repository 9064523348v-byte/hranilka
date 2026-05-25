import React from "react";
import { createRoot } from "react-dom/client";
import { Navigate, RouterProvider, createBrowserRouter } from "react-router-dom";
import "./styles.css";

import { AuthProvider } from "./shared/auth/AuthContext.jsx";
import { AdminRoute, ProtectedRoute } from "./shared/auth/ProtectedRoute.jsx";
import { AppLayout } from "./shared/layout/AppLayout.jsx";
import { FilesPage } from "./pages/FilesPage.jsx";
import { LoginPage } from "./pages/LoginPage.jsx";
import { UsersPage } from "./pages/UsersPage.jsx";

const router = createBrowserRouter([
  {
    path: "/login",
    element: <LoginPage />,
  },
  {
    path: "/",
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      {
        index: true,
        element: <Navigate to="/files" replace />,
      },
      {
        path: "files",
        element: <FilesPage />,
      },
      {
        path: "users",
        element: (
          <AdminRoute>
            <UsersPage />
          </AdminRoute>
        ),
      },
    ],
  },
  {
    path: "*",
    element: <Navigate to="/files" replace />,
  },
]);

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  </React.StrictMode>,
);
