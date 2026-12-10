import { ConciergeResultCard } from "@/lib/api";
import { formatAverageRating, formatDistance } from "@/lib/format";
import { ratingBadgeColor } from "@/lib/mapPins";

/**
 * Compact pizzeria card for a single AI Concierge tool result — reuses the
 * same rating-badge/distance formatting already used by the map/near-me
 * views (lib/format.ts, lib/mapPins.ts) so concierge results look
 * consistent with the rest of the app rather than inventing new styling.
 */
export function ConciergePizzeriaCard({ item }: { item: ConciergeResultCard }) {
  return (
    <a
      href={`/pizzerias/${item.id}`}
      className="block rounded-lg border border-gray-200 bg-white p-3 hover:border-blue-400 hover:shadow-sm transition"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-medium text-sm">{item.name}</p>
          {item.address && (
            <p className="text-xs text-gray-500">{item.address}</p>
          )}
          {item.distance_miles != null && (
            <p className="text-xs text-gray-400">
              {formatDistance(item.distance_miles)}
            </p>
          )}
        </div>
        <span
          className="shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold text-white"
          style={{ backgroundColor: ratingBadgeColor(item.average_rating) }}
        >
          {formatAverageRating(item.average_rating)}
        </span>
      </div>
      {item.method && (
        <p className="mt-1 text-[11px] uppercase tracking-wide text-gray-400">
          {item.method === "collaborative" ? "Picked for you" : "Recommended"}
        </p>
      )}
    </a>
  );
}
