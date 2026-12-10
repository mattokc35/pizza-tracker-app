"use client";

import { useEffect, useState } from "react";
import {
  ATTRIBUTE_WEIGHT_FIELDS,
  AttributeWeights,
  getMyWeights,
  updateMyWeights,
} from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";
import { AccountSettings } from "@/components/AccountSettings";

/**
 * "Taste preferences" settings page (Phase 5 — Intelligence): lets a
 * logged-in user set how much each of the 20 rating attributes matters to
 * them (0 = ignore it, 10 = matters most). These weights feed the
 * personalized weighted-attribute scoring half of the recommendation
 * engine (see GET /recommendations, app/recommendations.py) — they're
 * importance weights, not ratings.
 */
export default function PreferencesPage() {
  const { me, isLoading: userLoading } = useCurrentUser();
  const [weights, setWeights] = useState<AttributeWeights | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "saving" | "saved" | "error">(
    "loading"
  );

  useEffect(() => {
    if (userLoading) return;
    if (!me) {
      setStatus("idle");
      return;
    }
    let cancelled = false;
    getMyWeights()
      .then((result) => {
        if (cancelled) return;
        setWeights(result);
        setStatus("idle");
      })
      .catch(() => {
        if (!cancelled) setStatus("error");
      });
    return () => {
      cancelled = true;
    };
  }, [userLoading, me]);

  if (userLoading || status === "loading") {
    return <p className="text-sm text-gray-500">Loading…</p>;
  }

  if (!me) {
    return (
      <p className="text-sm text-gray-500">
        Log in to set your taste preferences.
      </p>
    );
  }

  if (!weights) {
    return (
      <p className="text-sm text-red-600">
        Couldn&apos;t load your preferences. Please try again.
      </p>
    );
  }

  async function save() {
    if (!weights) return;
    setStatus("saving");
    try {
      const updated = await updateMyWeights(weights);
      setWeights(updated);
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  }

  return (
    <div className="space-y-4 max-w-xl">
      <div>
        <h1 className="text-2xl font-semibold">Taste preferences</h1>
        <p className="text-sm text-gray-500">
          Tell us how much each attribute matters to you. We use these
          weights, combined with pizzerias&apos; attribute averages, to
          personalize your{" "}
          <a href="/for-you" className="text-blue-600 hover:underline">
            For You
          </a>{" "}
          recommendations.
        </p>
      </div>

      <div className="space-y-3">
        {ATTRIBUTE_WEIGHT_FIELDS.map(({ key, label }) => (
          <label key={key} className="block text-sm">
            <div className="flex items-center justify-between">
              <span>{label}</span>
              <span className="text-gray-500">{weights[key]}</span>
            </div>
            <input
              type="range"
              min={0}
              max={10}
              step={1}
              value={weights[key]}
              onChange={(e) =>
                setWeights({ ...weights, [key]: Number(e.target.value) })
              }
              className="w-full"
            />
          </label>
        ))}
      </div>

      {status === "error" && (
        <p className="text-sm text-red-600">
          Couldn&apos;t save your preferences. Please try again.
        </p>
      )}
      {status === "saved" && (
        <p className="text-sm text-green-700">Preferences saved.</p>
      )}

      <button
        className="text-sm px-4 py-2 rounded bg-blue-600 text-white disabled:opacity-50"
        disabled={status === "saving"}
        onClick={save}
      >
        Save preferences
      </button>

      <AccountSettings />
    </div>
  );
}
