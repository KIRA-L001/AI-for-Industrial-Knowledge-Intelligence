"use client";

import { Trash2, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";

import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { ApiError } from "@/lib/api";
import { dashboardRole, useAuthStore } from "@/lib/auth-store";
import {
  useDeleteDocument,
  useDocuments,
  useDownloadDocument,
  useUploadDocument,
} from "@/lib/hooks/use-documents";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const VISIBILITY_STYLES: Record<string, string> = {
  public: "bg-green-500/15 text-green-500",
  private: "bg-amber-500/15 text-amber-500",
};

export default function DocumentsPage() {
  const { data, isLoading } = useDocuments();
  const upload = useUploadDocument();
  const download = useDownloadDocument();
  const del = useDeleteDocument();
  const user = useAuthStore((s) => s.user);
  const isEngineer = dashboardRole(user) === "engineer";
  const inputRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);

  async function onFiles(files: FileList | null) {
    if (!files?.length) return;
    setError(null);
    try {
      for (const file of Array.from(files)) {
        await upload.mutateAsync(file);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
        <p className="text-sm text-muted-foreground">
          Upload PDF, DOCX, XLSX, CSV, or images. Processing status is tracked per document.
        </p>
      </div>

      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        className="flex w-full flex-col items-center gap-2 rounded-xl border-2 border-dashed border-border bg-card p-10 text-center transition hover:border-primary/50"
      >
        <UploadCloud className="h-8 w-8 text-muted-foreground" />
        <span className="font-medium">Click to upload</span>
        <span className="text-sm text-muted-foreground">
          {upload.isPending ? "Uploading…" : "PDF, DOCX, XLSX, CSV, PNG, JPG, TIFF (max 50 MB)"}
        </span>
      </button>
      <input
        ref={inputRef}
        type="file"
        multiple
        className="hidden"
        accept=".pdf,.docx,.xlsx,.csv,.png,.jpg,.jpeg,.tiff"
        onChange={(e) => onFiles(e.target.files)}
      />
      {error && <p className="text-sm text-destructive">{error}</p>}

      {isLoading ? (
        <p className="text-sm text-muted-foreground">Loading…</p>
      ) : (
        <Table>
          <THead>
            <TR>
              <TH>Filename</TH>
              <TH>Size</TH>
              <TH>Visibility</TH>
              <TH>Uploaded</TH>
              <TH>{""}</TH>
            </TR>
          </THead>
          <TBody>
            {(data?.items ?? []).map((d) => (
              <TR key={d.id}>
                <TD>
                  <button
                    type="button"
                    onClick={() => download.mutate({ id: d.id, filename: d.filename })}
                    className="font-medium text-primary hover:underline"
                    title="Download"
                  >
                    {d.filename}
                  </button>
                </TD>
                <TD>{formatBytes(d.size_bytes)}</TD>
                <TD>
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs capitalize ${
                      VISIBILITY_STYLES[d.visibility] ?? "bg-muted text-muted-foreground"
                    }`}
                  >
                    {d.visibility}
                  </span>
                </TD>
                <TD>{new Date(d.created_at).toLocaleString()}</TD>
                <TD className="text-right">
                  {/* Engineers may only delete their own uploads (backend-enforced too). */}
                  {(!isEngineer || d.uploaded_by === user?.id) && (
                    <button
                      type="button"
                      aria-label="Delete document"
                      title="Delete"
                      disabled={del.isPending}
                      onClick={() => {
                        if (window.confirm(`Delete ${d.filename}? This cannot be undone.`)) {
                          del.mutate(d.id);
                        }
                      }}
                      className="rounded p-1 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </TD>
              </TR>
            ))}
            {data?.items.length === 0 && (
              <TR>
                <TD className="text-muted-foreground" colSpan={5}>
                  No documents yet.
                </TD>
              </TR>
            )}
          </TBody>
        </Table>
      )}
    </div>
  );
}
