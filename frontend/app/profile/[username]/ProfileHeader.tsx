"use client";

import { useState } from "react";
import { UserProfile, updateMyProfile } from "@/lib/api";
import { useCurrentUser } from "@/lib/useCurrentUser";

/**
 * Renders the profile name/username heading, plus a self-service edit form
 * when the viewer is looking at their own profile (per the `name_primary`
 * layout: `name` as the big heading, `@username` as smaller secondary text
 * when a name is set, falling back to `username` alone otherwise).
 */
export default function ProfileHeader({ profile }: { profile: UserProfile }) {
  const { me } = useCurrentUser();
  const isOwnProfile = me?.username === profile.username;

  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(profile.name ?? "");
  const [username, setUsername] = useState(profile.username);
  const [displayed, setDisplayed] = useState({
    name: profile.name,
    username: profile.username,
  });
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setStatus("saving");
    setError(null);
    try {
      const updated = await updateMyProfile({
        name: name.trim() || undefined,
        username: username.trim() || undefined,
      });
      setDisplayed({ name: updated.name, username: updated.username });
      setStatus("idle");
      setEditing(false);
    } catch (err) {
      setStatus("error");
      setError(
        err instanceof Error && err.message.includes("(409)")
          ? "That username is already taken."
          : "Couldn't save your profile. Please try again."
      );
    }
  }

  if (editing) {
    return (
      <div className="space-y-2 max-w-sm">
        <label className="block text-sm">
          <span className="text-gray-500">Name</span>
          <input
            className="mt-1 w-full border rounded px-2 py-1"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="block text-sm">
          <span className="text-gray-500">Username</span>
          <input
            className="mt-1 w-full border rounded px-2 py-1"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        </label>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <div className="flex gap-2">
          <button
            className="text-sm px-3 py-1 rounded bg-blue-600 text-white disabled:opacity-50"
            disabled={status === "saving"}
            onClick={save}
          >
            Save
          </button>
          <button
            className="text-sm px-3 py-1 rounded border"
            onClick={() => {
              setEditing(false);
              setError(null);
              setName(displayed.name ?? "");
              setUsername(displayed.username);
            }}
          >
            Cancel
          </button>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-semibold">
          {displayed.name || displayed.username}
        </h1>
        {isOwnProfile && (
          <button
            className="text-xs text-blue-600 hover:underline"
            onClick={() => setEditing(true)}
          >
            Edit profile
          </button>
        )}
      </div>
      {displayed.name && (
        <p className="text-sm text-gray-500">@{displayed.username}</p>
      )}
    </div>
  );
}
