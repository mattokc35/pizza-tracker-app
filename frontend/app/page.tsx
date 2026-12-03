import Link from "next/link";
import { listPizzerias } from "@/lib/api";

export default async function HomePage() {
  let pizzerias;
  let loadError: string | null = null;
  try {
    pizzerias = await listPizzerias();
  } catch {
    loadError =
      "Could not reach the backend API. Is it running at NEXT_PUBLIC_API_URL?";
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Pizzerias</h1>

      {loadError && <p className="text-red-600 text-sm">{loadError}</p>}

      {pizzerias && pizzerias.items.length === 0 && (
        <p className="text-gray-500 text-sm">
          No pizzerias yet. <Link href="/pizzerias/new" className="text-blue-600 hover:underline">Add one</Link>.
        </p>
      )}

      <ul className="space-y-2">
        {pizzerias?.items.map((p) => (
          <li key={p.id} className="border rounded p-3 bg-white">
            <Link href={`/pizzerias/${p.id}`} className="font-medium text-blue-700 hover:underline">
              {p.name}
            </Link>
            {p.address && <p className="text-sm text-gray-500">{p.address}</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
