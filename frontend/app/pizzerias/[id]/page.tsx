import Link from "next/link";
import { getPizzeria } from "@/lib/api";
import { formatAverageRating } from "@/lib/format";

export default async function PizzeriaDetailPage({
  params,
}: {
  params: { id: string };
}) {
  const pizzeria = await getPizzeria(params.id);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">{pizzeria.name}</h1>
        {pizzeria.address && (
          <p className="text-gray-500 text-sm">{pizzeria.address}</p>
        )}
        <p className="mt-1 text-sm font-medium">
          Overall rating: {formatAverageRating(pizzeria.average_rating)}
        </p>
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
          {pizzeria.slices.map((s) => (
            <li
              key={s.id}
              className="border rounded p-3 bg-white flex items-center justify-between"
            >
              <div>
                <p className="font-medium">{s.style_name}</p>
                <p className="text-sm text-gray-500">
                  {formatAverageRating(s.average_rating)}
                </p>
              </div>
              <Link
                href={`/slices/${s.id}/rate`}
                className="text-sm text-blue-600 hover:underline"
              >
                Rate this slice
              </Link>
            </li>
          ))}
          {pizzeria.slices.length === 0 && (
            <p className="text-sm text-gray-500">No slices yet.</p>
          )}
        </ul>
      </div>
    </div>
  );
}
