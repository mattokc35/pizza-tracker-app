"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { createSlice } from "@/lib/api";

export default function NewSlicePage({
  params,
}: {
  params: { id: string };
}) {
  const router = useRouter();
  const [styleName, setStyleName] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await createSlice(params.id, styleName);
      // The pizzeria detail page is a Server Component; without a refresh,
      // Next.js's client-side router cache would reuse the RSC payload
      // fetched on the *previous* visit (right after creating the
      // pizzeria, before this slice existed) and show a stale "No slices
      // yet." list. router.refresh() must come *after* push so it
      // invalidates the cache entry for the page we just navigated to.
      router.push(`/pizzerias/${params.id}`);
      router.refresh();
    } catch {
      setError("Failed to add slice.");
    }
  }

  return (
    <div className="space-y-4 max-w-md">
      <h1 className="text-2xl font-semibold">Add a Slice</h1>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label htmlFor="styleName" className="block text-sm mb-1">
            Style Name
          </label>
          <input
            id="styleName"
            required
            value={styleName}
            onChange={(e) => setStyleName(e.target.value)}
            className="w-full border rounded p-2 text-sm"
            placeholder="e.g. Neapolitan, Sicilian, Grandma..."
          />
        </div>
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <button
          type="submit"
          className="bg-blue-600 text-white px-4 py-2 rounded text-sm"
        >
          Add Slice
        </button>
      </form>
    </div>
  );
}
