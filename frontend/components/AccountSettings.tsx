"use client";

import { useState } from "react";
import { deleteMyAccount, downloadMyDataExport } from "@/lib/api";

/**
 * Account data-subject-rights actions (Phase 7 — Privacy & Hardening):
 * data export/portability (GET /me/export) and account deletion / "right
 * to be forgotten" (DELETE /me). See docs/DATA_RETENTION.md for the
 * retention policy these actions implement.
 */
export function AccountSettings() {
  const [exportStatus, setExportStatus] = useState<"idle" | "downloading" | "error">("idle");
  const [deleteStatus, setDeleteStatus] = useState<
    "idle" | "confirming" | "deleting" | "deleted" | "error"
  >("idle");

  async function handleExport() {
    setExportStatus("downloading");
    try {
      await downloadMyDataExport();
      setExportStatus("idle");
    } catch {
      setExportStatus("error");
    }
  }

  async function handleDelete() {
    setDeleteStatus("deleting");
    try {
      await deleteMyAccount();
      setDeleteStatus("deleted");
    } catch {
      setDeleteStatus("error");
    }
  }

  if (deleteStatus === "deleted") {
    return (
      <section className="space-y-2 border-t pt-4">
        <h2 className="text-lg font-semibold">Account</h2>
        <p className="text-sm text-green-700">
          Your account has been deleted. You&apos;ve been logged out and
          your personal data will be fully purged within 30 days (see our
          data retention policy).
        </p>
        <a href="/auth/logout" className="text-sm text-blue-600 hover:underline">
          Log out
        </a>
      </section>
    );
  }

  return (
    <section className="space-y-3 border-t pt-4">
      <h2 className="text-lg font-semibold">Account</h2>

      <div className="space-y-1">
        <p className="text-sm text-gray-500">
          Download a copy of your data (profile, ratings, pizzerias/slices
          you&apos;ve added, photos, preferences, and concierge chat
          history).
        </p>
        <button
          className="text-sm px-4 py-2 rounded bg-gray-700 text-white disabled:opacity-50"
          disabled={exportStatus === "downloading"}
          onClick={handleExport}
        >
          {exportStatus === "downloading" ? "Preparing export…" : "Export my data"}
        </button>
        {exportStatus === "error" && (
          <p className="text-sm text-red-600">
            Couldn&apos;t export your data. Please try again.
          </p>
        )}
      </div>

      <div className="space-y-1">
        <p className="text-sm text-gray-500">
          Permanently delete your account. Your ratings and photos stay
          visible (reassigned to a deleted-user placeholder so pizzeria
          scores/history aren&apos;t affected), but your personal data is
          removed immediately and your account row is purged within 30
          days.
        </p>
        {deleteStatus === "idle" || deleteStatus === "error" ? (
          <button
            className="text-sm px-4 py-2 rounded bg-red-600 text-white disabled:opacity-50"
            onClick={() => setDeleteStatus("confirming")}
          >
            Delete my account
          </button>
        ) : (
          <div className="space-y-2">
            <p className="text-sm font-medium text-red-700">
              Are you sure? This can&apos;t be undone.
            </p>
            <div className="flex gap-2">
              <button
                className="text-sm px-4 py-2 rounded bg-red-600 text-white disabled:opacity-50"
                disabled={deleteStatus === "deleting"}
                onClick={handleDelete}
              >
                {deleteStatus === "deleting" ? "Deleting…" : "Yes, delete my account"}
              </button>
              <button
                className="text-sm px-4 py-2 rounded bg-gray-200"
                disabled={deleteStatus === "deleting"}
                onClick={() => setDeleteStatus("idle")}
              >
                Cancel
              </button>
            </div>
          </div>
        )}
        {deleteStatus === "error" && (
          <p className="text-sm text-red-600">
            Couldn&apos;t delete your account. Please try again.
          </p>
        )}
      </div>
    </section>
  );
}
