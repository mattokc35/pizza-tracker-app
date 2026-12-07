import { notFound } from "next/navigation";
import { getUserProfile } from "@/lib/api";

const BADGE_STYLES: Record<string, string> = {
  "Top Reviewer": "bg-yellow-100 text-yellow-800",
  "Prolific Reviewer": "bg-purple-100 text-purple-800",
  "Pizza Explorer": "bg-green-100 text-green-800",
};

export default async function ProfilePage({
  params,
}: {
  params: { username: string };
}) {
  let profile;
  try {
    profile = await getUserProfile(params.username);
  } catch (err) {
    // getPizzeria-style thrown Error carries the HTTP status in its message.
    if (err instanceof Error && err.message.includes("(404)")) {
      notFound();
    }
    throw err;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">{profile.username}</h1>
        <p className="text-sm text-gray-500">
          Member since{" "}
          {new Date(profile.created_at).toLocaleDateString(undefined, {
            year: "numeric",
            month: "long",
          })}
        </p>
      </div>

      {profile.badges.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {profile.badges.map((badge) => (
            <span
              key={badge}
              className={`text-xs font-medium px-2 py-1 rounded-full ${
                BADGE_STYLES[badge] ?? "bg-gray-100 text-gray-800"
              }`}
            >
              {badge}
            </span>
          ))}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 max-w-sm">
        <div className="border rounded p-4 bg-white text-center">
          <p className="text-2xl font-semibold">{profile.rating_count}</p>
          <p className="text-sm text-gray-500">Ratings submitted</p>
        </div>
        <div className="border rounded p-4 bg-white text-center">
          <p className="text-2xl font-semibold">
            {profile.pizzerias_rated_count}
          </p>
          <p className="text-sm text-gray-500">Pizzerias rated</p>
        </div>
      </div>
    </div>
  );
}
