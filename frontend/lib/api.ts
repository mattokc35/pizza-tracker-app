/**
 * Thin fetch wrapper for talking to the FastAPI backend.
 *
 * Attaches the logged-in user's Auth0 access token (a JWT, since
 * `lib/auth0.ts` requests the `AUTH0_AUDIENCE` audience) as an
 * `Authorization: Bearer <token>` header so the backend can verify it via
 * JWKS (see `backend/app/auth.py`) instead of running in AUTH_STUB_MODE.
 * If there's no active session, the request is sent without the header —
 * the backend stays in its stubbed/mock-user mode until real auth is live.
 */
// Server Components (e.g. the pizzeria list/detail pages) run this code
// inside the frontend container, where "localhost" refers to that
// container itself — not the backend container. `API_URL` (server-only,
// set to the `backend` service name in docker-compose.yml) is used there.
// Client components (e.g. the "Add Pizzeria"/rating forms) run in the
// browser, where only `NEXT_PUBLIC_API_BASE_URL` (pointing at the
// host-mapped port locally, or the public CloudFront backend domain in
// deployed environments — see `frontend/Dockerfile.prod` and
// `.github/workflows/deploy.yml`) is reachable. This must be the same
// name Next.js inlines into the browser bundle at build time, which is
// why it's a Docker *build* arg, not just a runtime container env var.
function resolveBaseUrl(): string {
  if (typeof window === "undefined") {
    return (
      process.env.API_URL ??
      process.env.NEXT_PUBLIC_API_BASE_URL ??
      "http://localhost:8000"
    );
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
}

async function getAuthHeader(): Promise<Record<string, string>> {
  try {
    if (typeof window === "undefined") {
      // Server Components / Server Actions: read the session cookie directly.
      const { auth0 } = await import("./auth0");
      const { token } = await auth0.getAccessToken();
      return token ? { Authorization: `Bearer ${token}` } : {};
    }
    // Client Components: ask the same-origin Next.js route (mounted by
    // middleware.ts) for the token; it reads the httpOnly session cookie
    // server-side and returns it as JSON.
    const res = await fetch("/auth/access-token", { credentials: "include" });
    if (!res.ok) return {};
    const { token } = await res.json();
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    // Not logged in, or Auth0 isn't fully configured yet — fall back to an
    // unauthenticated request.
    return {};
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const authHeader = await getAuthHeader();
  const res = await fetch(`${resolveBaseUrl()}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeader,
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Request to ${path} failed (${res.status}): ${body}`);
  }
  return res.json() as Promise<T>;
}

export interface Pizzeria {
  id: string;
  name: string;
  address: string | null;
  lat: number | null;
  lng: number | null;
  created_by: string;
  created_at: string;
  updated_at: string;
  // Populated only by listPizzeriasNear (a "near me" geo-distance search).
  distance_miles?: number | null;
  // Computed from all ratings across the pizzeria's slices; null if unrated.
  // Returned by both listPizzerias and listPizzeriasNear so the map view
  // can show a rating badge per pin without a per-pizzeria detail fetch.
  average_rating: number | null;
}

export interface PizzeriaList {
  items: Pizzeria[];
  total: number;
  page: number;
  page_size: number;
}

export interface Slice {
  id: string;
  pizzeria_id: string;
  style_name: string;
  created_by: string;
  created_at: string;
  updated_at: string;
  average_rating: number | null;
}

export interface PizzeriaDetail extends Pizzeria {
  slices: Slice[];
}

export interface RatingInput {
  crust_flavor: number;
  crust_texture: number;
  crust_consistency: number;
  char_bake_level: number;
  chew_crispiness_balance: number;
  sauce_flavor: number;
  sauce_viscosity: number;
  sauce_sweetness_acidity: number;
  sauce_amount: number;
  cheese_quality: number;
  cheese_distribution: number;
  cheese_grease_level: number;
  cheese_browning: number;
  value: number;
  ingredient_quality: number;
  freshness: number;
  slice_size: number;
  serving_temperature: number;
  crust_topping_ratio: number;
  reheat_quality?: number | null;
  speed_of_service?: number | null;
  notes?: string | null;
}

export function listPizzerias(page = 1, pageSize = 20) {
  return request<PizzeriaList>(
    `/pizzerias?page=${page}&page_size=${pageSize}`
  );
}

export function listPizzeriasNear(
  lat: number,
  lng: number,
  radiusMiles = 3,
  page = 1,
  pageSize = 50
) {
  const params = new URLSearchParams({
    lat: String(lat),
    lng: String(lng),
    radius_miles: String(radiusMiles),
    page: String(page),
    page_size: String(pageSize),
  });
  return request<PizzeriaList>(`/pizzerias?${params.toString()}`);
}

export function getPizzeria(id: string) {
  return request<PizzeriaDetail>(`/pizzerias/${id}`);
}

export function createPizzeria(input: {
  name: string;
  address?: string;
  lat?: number;
  lng?: number;
}) {
  return request<Pizzeria>(`/pizzerias`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function createSlice(pizzeriaId: string, styleName: string) {
  return request<Slice>(`/pizzerias/${pizzeriaId}/slices`, {
    method: "POST",
    body: JSON.stringify({ style_name: styleName }),
  });
}

export function submitRating(sliceId: string, input: RatingInput) {
  return request<RatingDetail>(`/slices/${sliceId}/ratings`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updatePizzeria(
  id: string,
  input: Partial<Pick<Pizzeria, "name" | "address" | "lat" | "lng">>
) {
  return request<Pizzeria>(`/pizzerias/${id}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function deletePizzeria(id: string) {
  return request<void>(`/pizzerias/${id}`, { method: "DELETE" });
}

export function updateSlice(
  pizzeriaId: string,
  sliceId: string,
  input: { style_name?: string }
) {
  return request<Slice>(`/pizzerias/${pizzeriaId}/slices/${sliceId}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function deleteSlice(pizzeriaId: string, sliceId: string) {
  return request<void>(`/pizzerias/${pizzeriaId}/slices/${sliceId}`, {
    method: "DELETE",
  });
}

export function deleteRating(ratingId: string) {
  return request<void>(`/ratings/${ratingId}`, { method: "DELETE" });
}

// ---------------------------------------------------------------------------
// Photos (Phase 4 — Media)
// ---------------------------------------------------------------------------
export type PhotoStatus = "awaiting_upload" | "processing" | "ready" | "rejected";
export type PhotoModerationStatus = "visible" | "removed";
export type PhotoTagSource = "ai" | "manual";

export interface PhotoTag {
  id: string;
  label: string;
  confidence: number;
  source: PhotoTagSource;
}

export interface Photo {
  id: string;
  rating_id: string;
  uploaded_by: string;
  status: PhotoStatus;
  moderation_status: PhotoModerationStatus;
  width: number | null;
  height: number | null;
  cdn_url: string | null;
  tags: PhotoTag[];
  created_at: string;
}

export interface PhotoPresignResult {
  photo_id: string;
  upload_url: string;
  required_headers: Record<string, string>;
}

/** Request limits mirroring backend Settings (max_photos_per_rating=5,
 * max_photo_size_bytes=10MB, allowed_photo_content_types). Exposed here so
 * the upload UI can validate client-side before hitting the API. */
export const MAX_PHOTOS_PER_RATING = 5;
export const MAX_PHOTO_SIZE_BYTES = 10 * 1024 * 1024;
export const ALLOWED_PHOTO_CONTENT_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
];

export function presignPhotoUpload(
  ratingId: string,
  input: { content_type: string; size_bytes: number }
) {
  return request<PhotoPresignResult>(`/ratings/${ratingId}/photos/presign`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/** PUTs raw file bytes to a presigned upload URL. Unlike `request()`, this
 * never attaches an Authorization/JSON header — a real S3 presigned URL
 * already encodes authorization in its query string, and the dev stub
 * route doesn't require auth. `uploadUrl` may be absolute (real S3) or
 * relative (the dev-only stub-storage route), so it's resolved against
 * the API base URL only when relative. */
export async function uploadPhotoBytes(
  uploadUrl: string,
  file: File,
  requiredHeaders: Record<string, string>
): Promise<void> {
  const absoluteUrl = uploadUrl.startsWith("http")
    ? uploadUrl
    : `${resolveBaseUrl()}${uploadUrl}`;
  const res = await fetch(absoluteUrl, {
    method: "PUT",
    body: file,
    headers: requiredHeaders,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Photo upload failed (${res.status}): ${body}`);
  }
}

export function completePhotoUpload(ratingId: string, photoId: string) {
  return request<Photo>(
    `/ratings/${ratingId}/photos/${photoId}/complete`,
    { method: "POST" }
  );
}

export function deletePhoto(ratingId: string, photoId: string) {
  return request<void>(`/ratings/${ratingId}/photos/${photoId}`, {
    method: "DELETE",
  });
}

export function flagPhoto(
  photoId: string,
  input: { reason: FlagReason; notes?: string | null }
) {
  return request<PhotoFlag>(`/photos/${photoId}/flags`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export interface PhotoFlag {
  id: string;
  photo_id: string;
  flagged_by: string;
  reason: FlagReason;
  status: FlagStatus;
  notes: string | null;
  created_at: string;
  resolved_at: string | null;
  resolved_by: string | null;
}

export interface PhotoFlagQueueItem extends PhotoFlag {
  photo: Photo;
}

export interface PhotoFlagQueueList {
  items: PhotoFlagQueueItem[];
  total: number;
}

export function listPhotoFlags(status: FlagStatus | "all" = "pending") {
  const params = status === "all" ? "" : `?status=${status}`;
  return request<PhotoFlagQueueList>(`/moderation/photo-flags${params}`);
}

export function resolvePhotoFlag(
  flagId: string,
  action: "dismiss" | "remove_photo"
) {
  return request(`/moderation/photo-flags/${flagId}/resolve`, {
    method: "POST",
    body: JSON.stringify({ action }),
  });
}

// ---------------------------------------------------------------------------
// Users / profiles / RBAC
// ---------------------------------------------------------------------------
export type UserRole = "user" | "moderator" | "admin";

export interface Me {
  id: string;
  auth0_sub: string;
  username: string;
  name: string | null;
  email: string;
  role: UserRole;
  created_at: string;
  updated_at: string;
}

export interface UserProfile {
  username: string;
  name: string | null;
  role: UserRole;
  created_at: string;
  rating_count: number;
  pizzerias_rated_count: number;
  badges: string[];
}

/** The current logged-in user's own DB record (role, username, etc). Used
 * client-side to gate moderation/admin UI. Returns null when logged out or
 * the request otherwise fails (e.g. Auth0 not configured yet). */
export async function getMe(): Promise<Me | null> {
  try {
    return await request<Me>(`/me`);
  } catch (err) {
    // useCurrentUser() only calls getMe() once useAuthUser() already
    // reports a logged-in user, so a failure here isn't the expected
    // "logged out" case — it usually means the frontend and backend auth
    // modes are out of sync (e.g. NEXT_PUBLIC_AUTH_STUB_MODE="true" but the
    // backend's AUTH_STUB_MODE is "false", often from a stray local
    // backend/.env left over from an abandoned real-Auth0 setup attempt).
    // Swallowing this completely used to make every login-gated feature
    // (Concierge widget, recommendations, etc) silently vanish with no way
    // to tell why, so at least surface it in the console during local dev.
    if (process.env.NODE_ENV !== "production") {
      console.warn("getMe() failed; treating the user as logged out:", err);
    }
    return null;
  }
}

/** Account deletion ("right to be forgotten" — see DELETE /me,
 * app/routers/me.py). Soft-deletes the account server-side; the resolved
 * promise means the request succeeded, not that the row is gone yet. */
export async function deleteMyAccount(): Promise<void> {
  const authHeader = await getAuthHeader();
  const res = await fetch(`${resolveBaseUrl()}/me`, {
    method: "DELETE",
    headers: { ...authHeader },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Request to /me failed (${res.status}): ${body}`);
  }
}

/** Data export / portability (see GET /me/export, app/routers/me.py).
 * Fetches the JSON blob directly (bypassing the generic `request()`
 * helper, which assumes a parsed-JSON return value) and triggers a
 * browser download using the backend's Content-Disposition filename. */
export async function downloadMyDataExport(): Promise<void> {
  const authHeader = await getAuthHeader();
  const res = await fetch(`${resolveBaseUrl()}/me/export`, {
    headers: { ...authHeader },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Request to /me/export failed (${res.status}): ${body}`);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const filename = disposition.match(/filename="?([^"]+)"?/)?.[1] ?? "pizza-tracker-export.json";
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function getUserProfile(username: string) {
  return request<UserProfile>(`/users/${encodeURIComponent(username)}`);
}

/** Fills in `name`/`username` from the Auth0 ID-token-derived profile data
 * the frontend has (name/nickname/email from `useUser()`), which the
 * backend can't see from the access token alone. A no-op server-side once
 * the user has manually edited a field via `updateMyProfile`. Safe to call
 * on every app load. */
export function syncProfile(input: {
  name?: string | null;
  nickname?: string | null;
  email?: string | null;
}) {
  return request<Me>(`/me/sync-profile`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/** Self-service edit of the current user's own name/username. */
export function updateMyProfile(input: {
  username?: string;
  name?: string;
}) {
  return request<Me>(`/me`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function updateUserRole(userId: string, role: UserRole) {
  return request<Me>(`/users/${userId}/role`, {
    method: "PATCH",
    body: JSON.stringify({ role }),
  });
}

// ---------------------------------------------------------------------------
// Rating flags / moderation
// ---------------------------------------------------------------------------
export type FlagReason = "inappropriate" | "spam" | "inaccurate" | "other";
export type FlagStatus = "pending" | "actioned" | "dismissed";

export interface RatingFlag {
  id: string;
  rating_id: string;
  flagged_by: string;
  reason: FlagReason;
  status: FlagStatus;
  notes: string | null;
  created_at: string;
  resolved_at: string | null;
  resolved_by: string | null;
}

export interface RatingDetail {
  id: string;
  slice_id: string;
  user_id: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  photos: Photo[];
}

export interface RatingDetailList {
  items: RatingDetail[];
  average_rating: number | null;
}

export function listSliceRatings(sliceId: string) {
  return request<RatingDetailList>(`/slices/${sliceId}/ratings`);
}

export interface FlagQueueItem extends RatingFlag {
  rating: RatingDetail;
}

export interface FlagQueueList {
  items: FlagQueueItem[];
  total: number;
}

export function flagRating(
  ratingId: string,
  input: { reason: FlagReason; notes?: string | null }
) {
  return request<RatingFlag>(`/ratings/${ratingId}/flags`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function listFlags(status: FlagStatus | "all" = "pending") {
  const params = status === "all" ? "" : `?status=${status}`;
  return request<FlagQueueList>(`/moderation/flags${params}`);
}

export function resolveFlag(
  flagId: string,
  action: "dismiss" | "delete_rating"
) {
  return request(`/moderation/flags/${flagId}/resolve`, {
    method: "POST",
    body: JSON.stringify({ action }),
  });
}

// ---------------------------------------------------------------------------
// Recommendations (Phase 5 — Intelligence)
// ---------------------------------------------------------------------------
/** All 20 per-attribute importance weights (0-10): 0 ignores an attribute
 * entirely, 10 weighs it most heavily when scoring a personalized
 * recommendation. Distinct from a *rating* of an attribute (see
 * RatingInput) — these say how much a user cares about each attribute,
 * not how good it was. */
export interface AttributeWeights {
  crust_flavor: number;
  crust_texture: number;
  crust_consistency: number;
  char_bake_level: number;
  chew_crispiness_balance: number;
  sauce_flavor: number;
  sauce_viscosity: number;
  sauce_sweetness_acidity: number;
  sauce_amount: number;
  cheese_quality: number;
  cheese_distribution: number;
  cheese_grease_level: number;
  cheese_browning: number;
  value: number;
  ingredient_quality: number;
  freshness: number;
  slice_size: number;
  serving_temperature: number;
  crust_topping_ratio: number;
  reheat_quality: number;
  speed_of_service: number;
}

/** Friendly labels + display order for the 20 attribute weight sliders. */
export const ATTRIBUTE_WEIGHT_FIELDS: { key: keyof AttributeWeights; label: string }[] = [
  { key: "crust_flavor", label: "Crust flavor" },
  { key: "crust_texture", label: "Crust texture" },
  { key: "crust_consistency", label: "Crust consistency" },
  { key: "char_bake_level", label: "Char / bake level" },
  { key: "chew_crispiness_balance", label: "Chew/crispiness balance" },
  { key: "sauce_flavor", label: "Sauce flavor" },
  { key: "sauce_viscosity", label: "Sauce viscosity" },
  { key: "sauce_sweetness_acidity", label: "Sauce sweetness/acidity" },
  { key: "sauce_amount", label: "Sauce amount" },
  { key: "cheese_quality", label: "Cheese quality" },
  { key: "cheese_distribution", label: "Cheese distribution" },
  { key: "cheese_grease_level", label: "Cheese grease level" },
  { key: "cheese_browning", label: "Cheese browning" },
  { key: "value", label: "Value" },
  { key: "ingredient_quality", label: "Ingredient quality" },
  { key: "freshness", label: "Freshness" },
  { key: "slice_size", label: "Slice size" },
  { key: "serving_temperature", label: "Serving temperature" },
  { key: "crust_topping_ratio", label: "Crust/topping ratio" },
  { key: "reheat_quality", label: "Reheat quality" },
  { key: "speed_of_service", label: "Speed of service" },
];

export function getMyWeights() {
  return request<AttributeWeights>(`/me/weights`);
}

export function updateMyWeights(weights: AttributeWeights) {
  return request<AttributeWeights>(`/me/weights`, {
    method: "PUT",
    body: JSON.stringify(weights),
  });
}

export type RecommendationMethod = "collaborative" | "weighted_fallback";

export interface Recommendation {
  id: string;
  name: string;
  address: string | null;
  lat: number | null;
  lng: number | null;
  average_rating: number | null;
  personalized_score: number;
  method: RecommendationMethod;
  attribute_score: number | null;
  collaborative_score: number | null;
}

export interface RecommendationList {
  items: Recommendation[];
  method_summary: RecommendationMethod;
}

export function getRecommendations(limit = 20) {
  return request<RecommendationList>(`/recommendations?limit=${limit}`);
}

// ---------------------------------------------------------------------------
// AI Concierge (Phase 6 — AI Concierge)
// ---------------------------------------------------------------------------
export interface ConciergeResultCard {
  id: string;
  name: string;
  address: string | null;
  lat: number | null;
  lng: number | null;
  average_rating: number | null;
  distance_miles: number | null;
  personalized_score: number | null;
  method: string | null;
}

export interface ConciergeMessageResponse {
  conversation_id: string;
  reply: string;
  results: ConciergeResultCard[];
}

export function sendConciergeMessage(message: string, conversationId?: string) {
  return request<ConciergeMessageResponse>(`/concierge/messages`, {
    method: "POST",
    body: JSON.stringify({
      message,
      conversation_id: conversationId ?? null,
    }),
  });
}

export interface ConciergeConversationSummary {
  id: string;
  created_at: string;
  updated_at: string;
}

export interface ConciergeConversationListResponse {
  items: ConciergeConversationSummary[];
}

export function listConciergeConversations() {
  return request<ConciergeConversationListResponse>(`/concierge/conversations`);
}
