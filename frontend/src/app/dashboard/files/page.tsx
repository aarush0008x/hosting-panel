"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText, Folder, FolderPlus, Search, Trash2, Upload } from "lucide-react";
import { useAuth, useToast } from "@/components/providers";
import {
  Alert,
  Button,
  Card,
  CardContent,
  CardHeader,
  Dialog,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Table,
  Td,
  Th,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import type { FileEntry, WebsiteItem } from "@/types/api";

export default function FileManagerPage() {
  const { session, hasPermission } = useAuth();
  const { notify } = useToast();
  const queryClient = useQueryClient();

  const [selectedSiteId, setSelectedSiteId] = useState("");
  const [currentPath, setCurrentPath] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [newDirName, setNewDirName] = useState("");
  const [editingFile, setEditingFile] = useState<{ path: string; content: string } | null>(null);
  const [newFileOpen, setNewFileOpen] = useState(false);
  const [newFileName, setNewFileName] = useState("");
  const [newFileContent, setNewFileContent] = useState("");

  const websites = useQuery({
    queryKey: ["hosting-websites", session?.active_organization.id],
    queryFn: () => apiRequest<WebsiteItem[]>("/hosting/websites"),
    enabled: Boolean(session),
  });

  const activeSiteId = selectedSiteId || websites.data?.[0]?.id || "";

  const files = useQuery({
    queryKey: ["files", activeSiteId, currentPath, searchQuery],
    queryFn: () => {
      const params = new URLSearchParams({ path: currentPath });
      if (searchQuery.trim()) params.set("q", searchQuery.trim());
      return apiRequest<FileEntry[]>(`/files/${activeSiteId}/list?${params.toString()}`);
    },
    enabled: Boolean(activeSiteId) && hasPermission("files:manage"),
  });

  const refreshFiles = () => queryClient.invalidateQueries({ queryKey: ["files", activeSiteId] });

  const handleOpenFile = async (path: string) => {
    try {
      const res = await apiRequest<{ path: string; content: string }>(
        `/files/${activeSiteId}/read?path=${encodeURIComponent(path)}`,
      );
      setEditingFile(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to read file", "error");
    }
  };

  const handleSaveFile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingFile) return;
    try {
      await apiRequest(`/files/${activeSiteId}/write`, {
        method: "POST",
        body: JSON.stringify(editingFile),
      });
      setEditingFile(null);
      await refreshFiles();
      notify("File saved", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save file", "error");
    }
  };

  const handleCreateFile = async (e: React.FormEvent) => {
    e.preventDefault();
    const target = currentPath ? `${currentPath}/${newFileName}` : newFileName;
    try {
      await apiRequest(`/files/${activeSiteId}/write`, {
        method: "POST",
        body: JSON.stringify({ path: target, content: newFileContent }),
      });
      setNewFileOpen(false);
      setNewFileName("");
      setNewFileContent("");
      await refreshFiles();
      notify("File created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create file", "error");
    }
  };

  const handleCreateDir = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDirName.trim()) return;
    const target = currentPath ? `${currentPath}/${newDirName.trim()}` : newDirName.trim();
    try {
      await apiRequest(`/files/${activeSiteId}/mkdir`, {
        method: "POST",
        body: JSON.stringify({ path: target }),
      });
      setNewDirName("");
      await refreshFiles();
      notify("Directory created", "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create directory", "error");
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeSiteId) return;
    const formData = new FormData();
    formData.append("path", currentPath);
    formData.append("file", file);
    try {
      await apiRequest(`/files/${activeSiteId}/upload`, { method: "POST", body: formData });
      await refreshFiles();
      notify(`Uploaded ${file.name}`, "success");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed", "error");
    } finally {
      e.target.value = "";
    }
  };

  const handleDelete = async (path: string) => {
    try {
      await apiRequest(`/files/${activeSiteId}/entry?path=${encodeURIComponent(path)}`, { method: "DELETE" });
      await refreshFiles();
      notify("Deleted entry", "info");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete", "error");
    }
  };

  if (!hasPermission("files:manage")) {
    return <Alert tone="warning">Your role does not permit file management.</Alert>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">File Manager</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Sandboxed website web-root explorer with directory-traversal enforcement.
          </p>
        </div>
        {websites.data && websites.data.length > 0 && (
          <Select value={activeSiteId} onChange={(e) => { setSelectedSiteId(e.target.value); setCurrentPath(""); }}>
            {websites.data.map((site) => (
              <option key={site.id} value={site.id}>{site.primary_domain}</option>
            ))}
          </Select>
        )}
      </div>

      {!activeSiteId ? (
        <EmptyState
          icon={<Folder className="h-5 w-5" />}
          title="No website selected"
          description="Provision a website under Websites & Domains first to manage its sandboxed files."
        />
      ) : (
        <Card>
          <CardHeader className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-center gap-2 text-xs font-mono">
              <Button variant="secondary" size="sm" onClick={() => setCurrentPath("")} disabled={!currentPath}>
                /public_html
              </Button>
              {currentPath && <span className="text-[var(--text-secondary)]">/ {currentPath}</span>}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="h-3.5 w-3.5 absolute left-2.5 top-2.5 text-[var(--text-muted)]" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search files..."
                  className="h-8 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] pl-8 pr-3 text-xs"
                />
              </div>
              <form onSubmit={handleCreateDir} className="flex items-center gap-1.5">
                <input
                  value={newDirName}
                  onChange={(e) => setNewDirName(e.target.value)}
                  placeholder="New folder"
                  className="h-8 w-28 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] px-2.5 text-xs"
                />
                <Button type="submit" variant="secondary" size="sm">
                  <FolderPlus className="h-3.5 w-3.5" />
                </Button>
              </form>
              <Button variant="secondary" size="sm" onClick={() => setNewFileOpen(true)}>
                New File
              </Button>
              <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] px-3 text-xs font-medium hover:bg-[var(--surface-subtle)]">
                <Upload className="h-3.5 w-3.5" />
                Upload
                <input type="file" className="hidden" onChange={handleUpload} />
              </label>
            </div>
          </CardHeader>
          <CardContent>
            {files.isLoading ? (
              <Skeleton className="h-44 w-full" />
            ) : !files.data?.length ? (
              <EmptyState icon={<Folder className="h-5 w-5" />} title="Directory is empty" description="Upload or create a file to begin." />
            ) : (
              <Table>
                <thead>
                  <tr>
                    <Th>Name</Th>
                    <Th>Permissions</Th>
                    <Th>Size</Th>
                    <Th>Modified</Th>
                    <Th className="text-right">Actions</Th>
                  </tr>
                </thead>
                <tbody>
                  {files.data.map((entry) => (
                    <tr key={entry.path}>
                      <Td>
                        <button
                          type="button"
                          onClick={() => (entry.is_dir ? setCurrentPath(entry.path) : handleOpenFile(entry.path))}
                          className="inline-flex items-center gap-2 font-medium text-[var(--text-primary)] hover:underline cursor-pointer"
                        >
                          {entry.is_dir ? <Folder className="h-4 w-4 text-amber-500" /> : <FileText className="h-4 w-4 text-[var(--text-muted)]" />}
                          {entry.name}
                        </button>
                      </Td>
                      <Td className="font-mono text-xs text-[var(--text-secondary)]">{entry.permissions}</Td>
                      <Td className="text-xs text-[var(--text-secondary)]">{entry.is_dir ? "—" : `${entry.size_bytes} B`}</Td>
                      <Td className="text-xs text-[var(--text-muted)]">{new Date(entry.modified_at).toLocaleString()}</Td>
                      <Td className="text-right space-x-1">
                        {!entry.is_dir && (
                          <a href={`/api/v1/files/${activeSiteId}/download?path=${encodeURIComponent(entry.path)}`} className="inline-flex items-center rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--surface-subtle)]">
                            <Download className="h-4 w-4" />
                          </a>
                        )}
                        <Button variant="ghost" size="sm" onClick={() => handleDelete(entry.path)}>
                          <Trash2 className="h-4 w-4 text-red-500" />
                        </Button>
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </CardContent>
        </Card>
      )}

      <Dialog open={Boolean(editingFile)} onClose={() => setEditingFile(null)} title={`Edit ${editingFile?.path ?? ""}`}>
        {editingFile && (
          <form onSubmit={handleSaveFile} className="space-y-4">
            <textarea
              rows={12}
              value={editingFile.content}
              onChange={(e) => setEditingFile({ ...editingFile, content: e.target.value })}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] p-3 font-mono text-xs"
            />
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setEditingFile(null)}>Cancel</Button>
              <Button type="submit">Save File</Button>
            </div>
          </form>
        )}
      </Dialog>

      <Dialog open={newFileOpen} onClose={() => setNewFileOpen(false)} title="Create Text File">
        <form onSubmit={handleCreateFile} className="space-y-4">
          <Input label="Filename" placeholder="robots.txt" value={newFileName} onChange={(e) => setNewFileName(e.target.value)} required />
          <textarea
            rows={8}
            value={newFileContent}
            onChange={(e) => setNewFileContent(e.target.value)}
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-elevated)] p-3 font-mono text-xs"
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setNewFileOpen(false)}>Cancel</Button>
            <Button type="submit">Create</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
