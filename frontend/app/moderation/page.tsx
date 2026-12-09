"use client";

import { useEffect, useState } from "react";
import {
  FlagQueueItem,
  FlagStatus,
  PhotoFlagQueueItem,
  listFlags,
  listPhotoFlags,
  resolveFlag,
  resolvePhotoFlag,
} from "@/lib/api";
import { isModerator, useCurrentUser } from "@/lib/useCurrentUser";

const STATUS_TABS: { value: FlagStatus | "all"; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "actioned", label: "Actioned" },
  { value: "dismissed", label: "Dismissed" },
  { value: "all", label: "All" },
];

const QUEUE_TABS: { value: "ratings" | "photos"; label: string }[] = [
  { value: "ratings", label: "Ratings" },
  { value: "photos", label: "Photos" },
];

function FlagRow({
  flag,
  onResolved,
}: {
  flag: FlagQueueItem;
  onResolved: (id: string) => void;
}) {
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");

  async function resolve(action: "dismiss" | "delete_rating") {
    setStatus("saving");
    try {
      await resolveFlag(flag.id, action);
      onResolved(flag.id);
    } catch {
      setStatus("error");
    }
  }

  return (
    <li className="border rounded p-3 bg-white space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium capitalize">{flag.reason}</p>
          {flag.notes && (
            <p className="text-sm text-gray-600 mt-1">{flag.notes}</p>
          )}
          <p className="text-sm text-gray-500 mt-1">
            Rating notes:{" "}
            {flag.rating.notes || (
              <span className="text-gray-400">none</span>
            )}
          </p>
        </div>
        <span className="text-xs text-gray-400 whitespace-nowrap">
          {new Date(flag.created_at).toLocaleDateString()}
        </span>
      </div>

      {flag.status === "pending" && (
        <div className="flex items-center gap-3 text-xs">
          <button
            type="button"
            onClick={() => resolve("dismiss")}
            disabled={status === "saving"}
            className="text-gray-600 hover:underline disabled:opacity-50"
          >
            Dismiss
          </button>
          <button
            type="button"
            onClick={() => resolve("delete_rating")}
            disabled={status === "saving"}
            className="text-red-600 hover:underline disabled:opacity-50"
          >
            Delete rating
          </button>
        </div>
      )}
      {flag.status !== "pending" && (
        <p className="text-xs text-gray-400 capitalize">{flag.status}</p>
      )}
      {status === "error" && (
        <p className="text-xs text-red-600">Could not resolve flag.</p>
      )}
    </li>
  );
}

function PhotoFlagRow({
  flag,
  onResolved,
}: {
  flag: PhotoFlagQueueItem;
  onResolved: (id: string) => void;
}) {
  const [status, setStatus] = useState<"idle" | "saving" | "error">("idle");

  async function resolve(action: "dismiss" | "remove_photo") {
    setStatus("saving");
    try {
      await resolvePhotoFlag(flag.id, action);
      onResolved(flag.id);
    } catch {
      setStatus("error");
    }
  }

  return (
    <li className="border rounded p-3 bg-white space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          {flag.photo.cdn_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={flag.photo.cdn_url}
              alt="Flagged photo"
              className="w-16 h-16 object-cover rounded border"
            />
          )}
          <div>
            <p className="text-sm font-medium capitalize">{flag.reason}</p>
            {flag.notes && (
              <p className="text-sm text-gray-600 mt-1">{flag.notes}</p>
            )}
          </div>
        </div>
        <span className="text-xs text-gray-400 whitespace-nowrap">
          {new Date(flag.created_at).toLocaleDateString()}
        </span>
      </div>

      {flag.status === "pending" && (
        <div className="flex items-center gap-3 text-xs">
          <button
            type="button"
            onClick={() => resolve("dismiss")}
            disabled={status === "saving"}
            className="text-gray-600 hover:underline disabled:opacity-50"
          >
            Dismiss
          </button>
          <button
            type="button"
            onClick={() => resolve("remove_photo")}
            disabled={status === "saving"}
            className="text-red-600 hover:underline disabled:opacity-50"
          >
            Remove photo
          </button>
        </div>
      )}
      {flag.status !== "pending" && (
        <p className="text-xs text-gray-400 capitalize">{flag.status}</p>
      )}
      {status === "error" && (
        <p className="text-xs text-red-600">Could not resolve flag.</p>
      )}
    </li>
  );
}

export default function ModerationPage() {
  const { me, isLoading } = useCurrentUser();
  const [queueTab, setQueueTab] = useState<"ratings" | "photos">("ratings");
  const [tab, setTab] = useState<FlagStatus | "all">("pending");
  const [flags, setFlags] = useState<FlagQueueItem[] | null>(null);
  const [photoFlags, setPhotoFlags] = useState<PhotoFlagQueueItem[] | null>(
    null
  );

  useEffect(() => {
    if (!isModerator(me)) return;
    if (queueTab === "ratings") {
      setFlags(null);
      listFlags(tab).then((result) => setFlags(result.items));
    } else {
      setPhotoFlags(null);
      listPhotoFlags(tab).then((result) => setPhotoFlags(result.items));
    }
  }, [tab, queueTab, me]);

  if (isLoading) {
    return <p className="text-sm text-gray-500">Loading…</p>;
  }

  if (!isModerator(me)) {
    return (
      <p className="text-sm text-gray-500">
        You need moderator or admin access to view this page.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Moderation queue</h1>

      <div className="flex items-center gap-4 text-sm">
        {QUEUE_TABS.map((t) => (
          <button
            key={t.value}
            type="button"
            onClick={() => setQueueTab(t.value)}
            className={`px-3 py-1 rounded ${
              queueTab === t.value
                ? "bg-blue-600 text-white"
                : "bg-gray-100 text-gray-600"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="flex items-center gap-4 text-sm border-b">
        {STATUS_TABS.map((t) => (
          <button
            key={t.value}
            type="button"
            onClick={() => setTab(t.value)}
            className={`pb-2 -mb-px border-b-2 ${
              tab === t.value
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-gray-500"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {queueTab === "ratings" && flags === null && (
        <p className="text-sm text-gray-500">Loading flags…</p>
      )}
      {queueTab === "ratings" && flags !== null && flags.length === 0 && (
        <p className="text-sm text-gray-500">No flags here.</p>
      )}
      {queueTab === "ratings" && flags !== null && flags.length > 0 && (
        <ul className="space-y-2">
          {flags.map((flag) => (
            <FlagRow
              key={flag.id}
              flag={flag}
              onResolved={(id) =>
                setFlags((prev) => prev?.filter((f) => f.id !== id) ?? null)
              }
            />
          ))}
        </ul>
      )}

      {queueTab === "photos" && photoFlags === null && (
        <p className="text-sm text-gray-500">Loading flags…</p>
      )}
      {queueTab === "photos" &&
        photoFlags !== null &&
        photoFlags.length === 0 && (
          <p className="text-sm text-gray-500">No flags here.</p>
        )}
      {queueTab === "photos" &&
        photoFlags !== null &&
        photoFlags.length > 0 && (
          <ul className="space-y-2">
            {photoFlags.map((flag) => (
              <PhotoFlagRow
                key={flag.id}
                flag={flag}
                onResolved={(id) =>
                  setPhotoFlags(
                    (prev) => prev?.filter((f) => f.id !== id) ?? null
                  )
                }
              />
            ))}
          </ul>
        )}
    </div>
  );
}
