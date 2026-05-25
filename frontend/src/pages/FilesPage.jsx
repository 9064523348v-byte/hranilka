import {
  Copy,
  ExternalLink,
  File as FileIcon,
  Folder,
  FolderPlus,
  Trash2,
  Upload,
} from "lucide-react";
import React from "react";
import { useEffect, useMemo, useRef, useState } from "react";

import { apiRequest } from "../shared/api/client.js";
import { useAuth } from "../shared/auth/AuthContext.jsx";

export function FilesPage() {
  const uploadInputRef = useRef(null);
  const { user } = useAuth();
  const [currentFolderId, setCurrentFolderId] = useState(null);
  const [folders, setFolders] = useState([]);
  const [files, setFiles] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);

  const isAdmin = user?.role === "admin";

  const currentFolders = useMemo(
    () => folders.filter((folder) => normalizeId(folder.parent_id) === currentFolderId),
    [currentFolderId, folders],
  );
  const currentFiles = useMemo(
    () => files.filter((file) => normalizeId(file.folder_id) === currentFolderId),
    [currentFolderId, files],
  );
  const breadcrumbs = useMemo(
    () => buildBreadcrumbs(folders, currentFolderId),
    [currentFolderId, folders],
  );

  async function loadManagerData() {
    setError("");
    setIsLoading(true);

    try {
      const [foldersData, filesData] = await Promise.all([
        apiRequest("/api/folders"),
        apiRequest("/api/files?limit=200&offset=0"),
      ]);
      setFolders(foldersData);
      setFiles(filesData);
    } catch (requestError) {
      setError(requestError.message || "Не удалось загрузить данные");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadManagerData();
  }, []);

  async function handleCreateFolder() {
    const name = window.prompt("Название папки");
    const trimmedName = name?.trim();
    if (!trimmedName) {
      return;
    }

    try {
      const folder = await apiRequest("/api/folders", {
        method: "POST",
        body: JSON.stringify({
          name: trimmedName,
          parent_id: currentFolderId,
        }),
      });
      setFolders((items) => [folder, ...items]);
      showNotice("Папка создана");
    } catch (requestError) {
      setError(requestError.message || "Не удалось создать папку");
    }
  }

  async function handleUpload(event) {
    const selectedFile = event.target.files?.[0];
    event.target.value = "";

    if (!selectedFile) {
      return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);
    if (currentFolderId) {
      formData.append("folder_id", currentFolderId);
    }

    setError("");
    setIsUploading(true);

    try {
      await apiRequest("/api/files/upload", {
        method: "POST",
        body: formData,
      });
      await loadManagerData();
      showNotice("Файл загружен");
    } catch (requestError) {
      setError(requestError.message || "Не удалось загрузить файл");
    } finally {
      setIsUploading(false);
    }
  }

  async function handleCopyLink(file) {
    try {
      const response = await apiRequest(`/api/files/${file.id}/link`);
      await navigator.clipboard.writeText(response.url);
      showNotice("Ссылка скопирована");
    } catch (requestError) {
      setError(requestError.message || "Не удалось скопировать ссылку");
    }
  }

  async function handleOpenFile(file) {
    try {
      const response = await apiRequest(`/api/files/${file.id}/link`);
      window.open(response.url, "_blank", "noopener,noreferrer");
    } catch (requestError) {
      setError(requestError.message || "Не удалось открыть файл");
    }
  }

  async function handleDeleteFile(file) {
    const confirmed = window.confirm(`Удалить файл "${file.original_name}"?`);
    if (!confirmed) {
      return;
    }

    try {
      await apiRequest(`/api/files/${file.id}`, { method: "DELETE" });
      setFiles((items) => items.filter((item) => item.id !== file.id));
      showNotice("Файл удален");
    } catch (requestError) {
      setError(requestError.message || "Не удалось удалить файл");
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
          <h1>Файлы</h1>
          <p>Папки, загрузки и ссылки для просмотра файлов.</p>
        </div>
        <div className="action-bar">
          <button className="secondary-button" type="button" onClick={handleCreateFolder}>
            <FolderPlus size={18} />
            <span>Создать папку</span>
          </button>
          <button
            className="primary-button compact"
            disabled={isUploading}
            type="button"
            onClick={() => uploadInputRef.current?.click()}
          >
            <Upload size={18} />
            <span>{isUploading ? "Загрузка..." : "Загрузить файл"}</span>
          </button>
          <input ref={uploadInputRef} className="visually-hidden" type="file" onChange={handleUpload} />
        </div>
      </div>

      <nav className="breadcrumbs" aria-label="Путь">
        <button type="button" onClick={() => setCurrentFolderId(null)}>
          Все файлы
        </button>
        {breadcrumbs.map((folder) => (
          <button key={folder.id} type="button" onClick={() => setCurrentFolderId(folder.id)}>
            {folder.name}
          </button>
        ))}
      </nav>

      {notice ? <div className="success-banner">{notice}</div> : null}
      {error ? <div className="error-banner">{error}</div> : null}

      <section className="table-surface">
        {isLoading ? <div className="screen-state">Загрузка файлового менеджера...</div> : null}
        {!isLoading && currentFolders.length === 0 && currentFiles.length === 0 ? (
          <div className="empty-state">В этой папке пока пусто.</div>
        ) : null}
        {!isLoading && (currentFolders.length > 0 || currentFiles.length > 0) ? (
          <table>
            <thead>
              <tr>
                <th>Название</th>
                <th>Тип</th>
                <th>Размер</th>
                <th>Создан</th>
                <th className="actions-column" />
              </tr>
            </thead>
            <tbody>
              {currentFolders.map((folder) => (
                <tr key={folder.id}>
                  <td>
                    <button className="name-button" type="button" onClick={() => setCurrentFolderId(folder.id)}>
                      <Folder size={18} />
                      <span>{folder.name}</span>
                    </button>
                  </td>
                  <td>Папка</td>
                  <td>-</td>
                  <td>{formatDate(folder.created_at)}</td>
                  <td />
                </tr>
              ))}
              {currentFiles.map((file) => (
                <tr key={file.id}>
                  <td>
                    <div className="file-name">
                      <FileIcon size={18} />
                      <span>{file.original_name}</span>
                    </div>
                  </td>
                  <td>{file.mime_type}</td>
                  <td>{formatBytes(file.size)}</td>
                  <td>{formatDate(file.created_at)}</td>
                  <td>
                    <div className="row-actions">
                      <button type="button" title="Скопировать ссылку" onClick={() => handleCopyLink(file)}>
                        <Copy size={16} />
                      </button>
                      <button type="button" title="Открыть файл" onClick={() => handleOpenFile(file)}>
                        <ExternalLink size={16} />
                      </button>
                      {isAdmin ? (
                        <button
                          className="danger-action"
                          type="button"
                          title="Удалить файл"
                          onClick={() => handleDeleteFile(file)}
                        >
                          <Trash2 size={16} />
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
      </section>
    </main>
  );
}

function normalizeId(value) {
  return value || null;
}

function buildBreadcrumbs(folders, currentFolderId) {
  const byId = new Map(folders.map((folder) => [folder.id, folder]));
  const trail = [];
  let current = byId.get(currentFolderId);

  while (current) {
    trail.unshift(current);
    current = current.parent_id ? byId.get(current.parent_id) : null;
  }

  return trail;
}

function formatDate(value) {
  return new Date(value).toLocaleString();
}

function formatBytes(bytes) {
  if (!bytes) {
    return "0 B";
  }

  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** index;

  return `${value.toFixed(value >= 10 || index === 0 ? 0 : 1)} ${units[index]}`;
}
