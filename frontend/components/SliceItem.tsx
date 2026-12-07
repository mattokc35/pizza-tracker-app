"use client";

import { useState } from "react";
import Link from "next/link";
import { Slice, deleteSlice, updateSlice } from "@/lib/api";
import { formatAverageRating } from "@/lib/format";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";
import { RatingsList } from "./RatingsList";

export function SliceItem({
  pizzeriaId,
  slice,
  onDeleted,
}: {
  pizzeriaId: string;
  slice: Slice;
  onDeleted: (id: string) => void;
}) {
  const { me } = useCurrentUser();
  const [showRatings, setShowRatings] = useState(false);
  const [editing, setEditing] = useState(false);
  const [styleName, setStyleName] = useState(slice.style_name);
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");

  async function handleSave() {
    setStatus("saving");
    try {
      await updateSlice(pizzeriaId, slice.id, { style_name: styleName });
      setStatus("idle");
      setEditing(false);
    } catch {
      setStatus("error");
    }
  }

  async function handleDelete() {
    if (!confirm(`Delete slice "${slice.style_name}" and all its ratings?`)) {
      return;
    }
    setStatus("saving");
    try {
      await deleteSlice(pizzeriaId, slice.id);
      onDeleted(slice.id);
    } catch {
      setStatus("error");
    }
  }

  return (
    <li className="border rounded p-3 bg-white space-y-2">
      <div className="flex items-center justify-between">
        <div>
          {editing ? (
            <input
              value={styleName}
              onChange={(e) => setStyleName(e.target.value)}
              className="border rounded px-2 py-1 text-sm"
            />
          ) : (
            <p className="font-medium">{slice.style_name}</p>
          )}
          <p className="text-sm text-gray-500">
            {formatAverageRating(slice.average_rating)}
          </p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <button
            type="button"
            onClick={() => setShowRatings((v) => !v)}
            className="text-blue-600 hover:underline"
          >
            {showRatings ? "Hide ratings" : "Show ratings"}
          </button>
          <Link
            href={`/slices/${slice.id}/rate`}
            className="text-blue-600 hover:underline"
          >
            Rate this slice
          </Link>
          {isModerator(me) && !editing && (
            <>
              <button
                type="button"
                onClick={() => setEditing(true)}
                className="text-blue-600 hover:underline"
              >
                Edit
              </button>
              <button
                type="button"
                onClick={handleDelete}
                disabled={status === "saving"}
                className="text-red-600 hover:underline disabled:opacity-50"
              >
                Delete
              </button>
            </>
          )}
          {editing && (
            <>
              <button
                type="button"
                onClick={handleSave}
                disabled={status === "saving"}
                className="text-green-600 hover:underline disabled:opacity-50"
              >
                Save
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setStyleName(slice.style_name);
                }}
                className="text-gray-500 hover:underline"
              >
                Cancel
              </button>
            </>
          )}
        </div>
      </div>
      {status === "error" && (
        <p className="text-sm text-red-600">Something went wrong.</p>
      )}
      {showRatings && <RatingsList sliceId={slice.id} />}
    </li>
  );
}
