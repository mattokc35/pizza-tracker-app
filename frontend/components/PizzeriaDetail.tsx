"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import { Pizzeria, Slice, deletePizzeria, updatePizzeria } from "@/lib/api";
import { formatAverageRating } from "@/lib/format";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";
import { SliceItem } from "./SliceItem";

/** Client wrapper for the pizzeria detail page: renders pizzeria details
 * (with moderator-gated edit/delete) and the slice list (with per-slice
 * moderator edit/delete + rating flag/delete), using local state so
 * deletes/edits reflect immediately without a full page reload. */
export function PizzeriaDetail({
  pizzeria: initialPizzeria,
  slices: initialSlices,
}: {
  pizzeria: Pizzeria;
  slices: Slice[];
}) {
  const router = useRouter();
  const { me } = useCurrentUser();
  const [pizzeria, setPizzeria] = useState(initialPizzeria);
  const [slices, setSlices] = useState(initialSlices);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(pizzeria.name);
  const [address, setAddress] = useState(pizzeria.address ?? "");
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");

  async function handleSave() {
    setStatus("saving");
    try {
      const updated = await updatePizzeria(pizzeria.id, { name, address });
      setPizzeria(updated);
      setStatus("idle");
      setEditing(false);
    } catch {
      setStatus("error");
    }
  }

  async function handleDelete() {
    if (
      !confirm(
        `Delete "${pizzeria.name}" and all its slices/ratings? This cannot be undone.`
      )
    ) {
      return;
    }
    setStatus("saving");
    try {
      await deletePizzeria(pizzeria.id);
      router.push("/");
    } catch {
      setStatus("error");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-start justify-between">
          <div>
            {editing ? (
              <div className="space-y-2">
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="border rounded px-2 py-1 text-xl font-semibold w-full"
                />
                <input
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="Address"
                  className="border rounded px-2 py-1 text-sm w-full"
                />
              </div>
            ) : (
              <>
                <h1 className="text-2xl font-semibold">{pizzeria.name}</h1>
                {pizzeria.address && (
                  <p className="text-gray-500 text-sm">{pizzeria.address}</p>
                )}
              </>
            )}
            <p className="mt-1 text-sm font-medium">
              Overall rating: {formatAverageRating(pizzeria.average_rating)}
            </p>
          </div>
          {isModerator(me) && (
            <div className="flex items-center gap-3 text-sm">
              {editing ? (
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
                    onClick={() => setEditing(false)}
                    className="text-gray-500 hover:underline"
                  >
                    Cancel
                  </button>
                </>
              ) : (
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
            </div>
          )}
        </div>
        {status === "error" && (
          <p className="text-sm text-red-600 mt-2">Something went wrong.</p>
        )}
      </div>

      <div>
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-medium">Slices</h2>
          <Link
            href={`/pizzerias/${pizzeria.id}/slices/new`}
            className="text-sm text-blue-600 hover:underline"
          >
            Add slice
          </Link>
        </div>
        <ul className="mt-2 space-y-2">
          {slices.map((s) => (
            <SliceItem
              key={s.id}
              pizzeriaId={pizzeria.id}
              slice={s}
              onDeleted={(id) =>
                setSlices((prev) => prev.filter((slice) => slice.id !== id))
              }
            />
          ))}
          {slices.length === 0 && (
            <p className="text-sm text-gray-500">No slices yet.</p>
          )}
        </ul>
      </div>
    </div>
  );
}
