"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Recommendation, RecommendationMethod, getRecommendations } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

const METHOD_LABELS: Record<RecommendationMethod, string> = {
  collaborative: "Based on similar users",
  weighted_fallback: "Based on your taste preferences",
};

function RecommendationCard({ item }: { item: Recommendation }) {
  return (
    <li className="border rounded p-3 bg-white space-y-1">
      <div className="flex items-start justify-between gap-3">
        <Link
          href={`/pizzerias/${item.id}`}
          className="font-medium text-blue-700 hover:underline"
        >
          {item.name}
        </Link>
        <span className="text-sm font-semibold">
          {item.personalized_score.toFixed(1)}
          <span className="text-gray-400 font-normal">/10</span>
        </span>
      </div>
      {item.address && <p className="text-sm text-gray-500">{item.address}</p>}
      <p className="text-xs text-gray-400">{METHOD_LABELS[item.method]}</p>
    </li>
  );
}

/**
 * "For You" feed (Phase 5 — Intelligence): a logged-in user's personalized
 * recommendations, ranked by the hybrid recommendation engine (see GET
 * /recommendations). Distinct from the home page's full pizzeria list —
 * this only shows pizzerias the user hasn't rated yet, ranked for them
 * specifically.
 */
export default function ForYouPage() {
  const { me, isLoading: userLoading } = useCurrentUser();
  const [recommendations, setRecommendations] = useState<Recommendation[] | null>(
    null
  );
  const [status, setStatus] = useState<"loading" | "idle" | "error">("loading");

  useEffect(() => {
    if (userLoading) return;
    if (!me) {
      setStatus("idle");
      return;
    }
    let cancelled = false;
    getRecommendations()
      .then((result) => {
        if (cancelled) return;
        setRecommendations(result.items);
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
        Log in to see your personalized recommendations.
      </p>
    );
  }

  if (status === "error") {
    return (
      <p className="text-sm text-red-600">
        Couldn&apos;t load your recommendations. Please try again.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">For You</h1>
        <p className="text-sm text-gray-500">
          Personalized picks based on your{" "}
          <Link href="/preferences" className="text-blue-600 hover:underline">
            taste preferences
          </Link>{" "}
          and users with similar ratings.
        </p>
      </div>

      {recommendations && recommendations.length === 0 && (
        <p className="text-sm text-gray-500">
          No recommendations yet — rate a few slices to help us learn your
          taste, or check back once more pizzerias have ratings.
        </p>
      )}

      <ul className="space-y-2">
        {recommendations?.map((item) => (
          <RecommendationCard key={item.id} item={item} />
        ))}
      </ul>
    </div>
  );
}
