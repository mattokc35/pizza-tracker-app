"use client";

import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
} from "react";
import {
  APIProvider,
  Map as GoogleMap,
  toLatLngLiteral,
  useMap,
  useMapsLibrary,
} from "@vis.gl/react-google-maps";
import { MarkerClusterer } from "@googlemaps/markerclusterer";

import type { Pizzeria } from "@/lib/api";
import { formatAverageRating, formatDistance, formatRatingBadge } from "@/lib/format";
import { ratingBadgeColor } from "@/lib/mapPins";
import { viewportRadiusMiles } from "@/lib/mapViewport";

// How long to wait after the map goes idle (stops panning/zooming) before
// reporting the new viewport, so a continuous drag/zoom gesture (which
// fires many intermediate "idle" events as it settles) triggers one
// refetch instead of many.
const VIEWPORT_CHANGE_DEBOUNCE_MS = 400;

// A browser-exposed key, restricted (in Cloud Console) to HTTP referrers and
// the Maps JavaScript API — a different restriction than the server-side
// geocoding key, which should stay IP-restricted to the Geocoding API only.
// A Map ID is required to use Advanced Markers (custom pin/cluster content);
// create a free one in Cloud Console > Google Maps Platform > Map Management.
const GOOGLE_MAPS_API_KEY = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY ?? "";
const GOOGLE_MAPS_MAP_ID = process.env.NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID ?? "";

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function pizzeriaPinElement(pizzeria: Pizzeria, isSelected: boolean): HTMLDivElement {
  const color = ratingBadgeColor(pizzeria.average_rating);
  const size = isSelected ? 38 : 32;
  const ring = isSelected
    ? "0 0 0 3px rgba(37,99,235,0.6)"
    : "0 1px 4px rgba(0,0,0,0.35)";
  const el = document.createElement("div");
  el.style.cssText = `width:${size}px;height:${size}px;border-radius:9999px;
    background:${color};color:#fff;font-weight:600;
    font-size:${isSelected ? 13 : 11}px;display:flex;align-items:center;
    justify-content:center;border:2px solid #fff;box-shadow:${ring};
    font-family:system-ui,-apple-system,sans-serif;cursor:pointer;`;
  el.textContent = formatRatingBadge(pizzeria.average_rating);
  return el;
}

function userLocationPinElement(): HTMLDivElement {
  const el = document.createElement("div");
  el.style.cssText =
    "background:#2563eb;border:2px solid white;border-radius:9999px;" +
    "width:16px;height:16px;box-shadow:0 0 0 2px #2563eb55;";
  return el;
}

function clusterPinElement(count: number): HTMLDivElement {
  const size = count >= 50 ? 48 : count >= 10 ? 42 : 36;
  const el = document.createElement("div");
  el.style.cssText = `width:${size}px;height:${size}px;border-radius:9999px;
    background:#1f2937;color:#fff;font-weight:600;font-size:13px;
    display:flex;align-items:center;justify-content:center;
    border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35);
    font-family:system-ui,-apple-system,sans-serif;cursor:pointer;`;
  el.textContent = String(count);
  return el;
}

function pizzeriaPopupHtml(pizzeria: Pizzeria): string {
  const distanceLine =
    pizzeria.distance_miles != null
      ? `<p style="margin:2px 0;color:#6b7280;font-size:12px;">${escapeHtml(
          formatDistance(pizzeria.distance_miles)
        )}</p>`
      : "";
  return `
    <div style="min-width:160px;font-family:system-ui,-apple-system,sans-serif;">
      <p style="margin:0 0 2px;font-weight:600;font-size:14px;">${escapeHtml(
        pizzeria.name
      )}</p>
      ${
        pizzeria.address
          ? `<p style="margin:0 0 4px;color:#4b5563;font-size:12px;">${escapeHtml(
              pizzeria.address
            )}</p>`
          : ""
      }
      <p style="margin:0 0 2px;font-size:12px;">${escapeHtml(
        formatAverageRating(pizzeria.average_rating)
      )}</p>
      ${distanceLine}
      <a href="/pizzerias/${pizzeria.id}" style="font-size:12px;color:#2563eb;font-weight:500;">View details &rarr;</a>
    </div>
  `;
}

interface GeocodedPizzeria extends Pizzeria {
  lat: number;
  lng: number;
}

export interface PizzeriaMapHandle {
  /** Pans/zooms to and opens the info window for the given pizzeria's pin.
   * No-op if not found/geocoded. */
  focusPizzeria: (id: string) => void;
}

export interface MapViewport {
  center: { lat: number; lng: number };
  /** Distance from `center` to the farthest visible corner, in miles — a
   * circle of this radius fully covers the (smaller, rectangular) on-screen
   * viewport. */
  radiusMiles: number;
}

interface PizzeriaMapProps {
  pizzerias: Pizzeria[];
  userLocation?: { lat: number; lng: number } | null;
  center?: [number, number];
  zoom?: number;
  selectedId?: string | null;
  onSelectPizzeria?: (id: string) => void;
  /** Called (debounced) whenever the user pans or zooms the map, so the
   * parent can refetch pizzerias for the newly visible area. */
  onViewportChange?: (viewport: MapViewport) => void;
}

const DEFAULT_CENTER = { lat: 39.8283, lng: -98.5795 };
const USER_LOCATION_ZOOM = 13;
const FOCUS_ZOOM = 15;

/** Renders pizzeria pins as clustered Advanced Markers (via
 * @googlemaps/markerclusterer) rather than one marker per pin, so dense
 * areas collapse into count badges instead of overlapping pins. Markers are
 * managed imperatively (not as React children) since the clusterer needs
 * direct access to the underlying google.maps.marker.AdvancedMarkerElement
 * instances. */
function ClusteredPizzeriaMarkers({
  pizzerias,
  selectedId,
  onOpenInfo,
  markersRef,
}: {
  pizzerias: GeocodedPizzeria[];
  selectedId?: string | null;
  onOpenInfo: (pizzeria: GeocodedPizzeria, marker: google.maps.marker.AdvancedMarkerElement) => void;
  markersRef: React.MutableRefObject<Map<string, google.maps.marker.AdvancedMarkerElement>>;
}) {
  const map = useMap();
  const markerLib = useMapsLibrary("marker");
  const clustererRef = useRef<MarkerClusterer | null>(null);

  useEffect(() => {
    if (!map) return;
    const clusterer = new MarkerClusterer({
      map,
      renderer: {
        render: ({ count, position }) =>
          new google.maps.marker.AdvancedMarkerElement({
            position,
            content: clusterPinElement(count),
            zIndex: 1,
          }),
      },
    });
    clustererRef.current = clusterer;
    return () => {
      clusterer.clearMarkers();
      clustererRef.current = null;
    };
  }, [map]);

  useEffect(() => {
    if (!map || !markerLib || !clustererRef.current) return;
    const clusterer = clustererRef.current;
    const markers = markersRef.current;

    clusterer.clearMarkers();
    markers.clear();

    const newMarkers = pizzerias.map((pizzeria) => {
      const marker = new markerLib.AdvancedMarkerElement({
        position: { lat: pizzeria.lat, lng: pizzeria.lng },
        content: pizzeriaPinElement(pizzeria, pizzeria.id === selectedId),
        title: pizzeria.name,
      });
      marker.addListener("click", () => onOpenInfo(pizzeria, marker));
      markers.set(pizzeria.id, marker);
      return marker;
    });

    clusterer.addMarkers(newMarkers);
    // selectedId is handled by the icon-swap effect below, not by rebuilding
    // markers on every selection change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, markerLib, pizzerias]);

  // Re-selecting (without rebuilding all markers/the clusterer) just swaps
  // pin content so the previously selected pin reverts to its normal size.
  useEffect(() => {
    markersRef.current.forEach((marker, id) => {
      const pizzeria = pizzerias.find((p) => p.id === id);
      if (pizzeria) {
        marker.content = pizzeriaPinElement(pizzeria, id === selectedId);
      }
    });
  }, [selectedId, pizzerias, markersRef]);

  return null;
}

function UserLocationMarker({ position }: { position: { lat: number; lng: number } | null | undefined }) {
  const map = useMap();
  const markerLib = useMapsLibrary("marker");
  const markerRef = useRef<google.maps.marker.AdvancedMarkerElement | null>(null);

  useEffect(() => {
    if (!map || !markerLib) return;
    if (!position) {
      if (markerRef.current) markerRef.current.map = null;
      return;
    }
    if (!markerRef.current) {
      markerRef.current = new markerLib.AdvancedMarkerElement({
        map,
        content: userLocationPinElement(),
        title: "You are here",
        zIndex: 2,
      });
    }
    markerRef.current.position = position;
    markerRef.current.map = map;
  }, [map, markerLib, position]);

  useEffect(
    () => () => {
      if (markerRef.current) markerRef.current.map = null;
    },
    []
  );

  return null;
}

/** Reports the map's center + an estimated covering radius (debounced)
 * every time the map goes idle (pan/zoom/programmatic recenter all fire
 * Google Maps' "idle" event once they settle), so the parent can refetch
 * pizzerias for whatever area is currently on screen. */
function ViewportChangeReporter({
  onViewportChange,
}: {
  onViewportChange?: (viewport: MapViewport) => void;
}) {
  const map = useMap();
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!map || !onViewportChange) return;

    const listener = map.addListener("idle", () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      timeoutRef.current = setTimeout(() => {
        const center = map.getCenter();
        const bounds = map.getBounds();
        if (!center || !bounds) return;
        const centerLiteral = toLatLngLiteral(center);
        const radiusMiles = viewportRadiusMiles(
          centerLiteral,
          toLatLngLiteral(bounds.getNorthEast())
        );
        onViewportChange({ center: centerLiteral, radiusMiles });
      }, VIEWPORT_CHANGE_DEBOUNCE_MS);
    });

    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      listener.remove();
    };
  }, [map, onViewportChange]);

  return null;
}

/** Pans/zooms the map (imperatively, so it doesn't fight the user's own
 * panning) whenever the center the parent wants changes — on first
 * geolocation and whenever a different pizzeria/location is focused. */
function MapRecenterOnChange({
  center,
  zoom,
}: {
  center: { lat: number; lng: number };
  zoom: number;
}) {
  const map = useMap();
  const prevKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (!map) return;
    const key = `${center.lat},${center.lng},${zoom}`;
    if (prevKeyRef.current === key) return;
    prevKeyRef.current = key;
    map.panTo(center);
    map.setZoom(zoom);
  }, [map, center, zoom]);

  return null;
}

interface MapContentProps extends PizzeriaMapProps {
  handleRef: React.Ref<PizzeriaMapHandle>;
}

function MapContent({
  pizzerias,
  userLocation,
  center,
  zoom = 4,
  selectedId,
  onSelectPizzeria,
  onViewportChange,
  handleRef,
}: MapContentProps) {
  const map = useMap();
  const mapsLib = useMapsLibrary("maps");
  const markersRef = useRef<Map<string, google.maps.marker.AdvancedMarkerElement>>(new Map());
  const infoWindowRef = useRef<google.maps.InfoWindow | null>(null);

  useEffect(() => {
    if (!mapsLib) return;
    infoWindowRef.current = new mapsLib.InfoWindow();
    return () => infoWindowRef.current?.close();
  }, [mapsLib]);

  const geocoded = pizzerias.filter(
    (p): p is GeocodedPizzeria => p.lat != null && p.lng != null
  );

  const openInfo = useCallback(
    (pizzeria: GeocodedPizzeria, marker: google.maps.marker.AdvancedMarkerElement) => {
      if (!map || !infoWindowRef.current) return;
      infoWindowRef.current.setContent(pizzeriaPopupHtml(pizzeria));
      infoWindowRef.current.open({ map, anchor: marker });
    },
    [map]
  );

  const handleOpenInfo = useCallback(
    (pizzeria: GeocodedPizzeria, marker: google.maps.marker.AdvancedMarkerElement) => {
      onSelectPizzeria?.(pizzeria.id);
      openInfo(pizzeria, marker);
    },
    [onSelectPizzeria, openInfo]
  );

  useImperativeHandle(
    handleRef,
    () => ({
      focusPizzeria(id: string) {
        const marker = markersRef.current.get(id);
        const pizzeria = geocoded.find((p) => p.id === id);
        if (!marker || !map || !pizzeria) return;
        if (marker.position) {
          map.panTo(toLatLngLiteral(marker.position));
          if ((map.getZoom() ?? 0) < FOCUS_ZOOM) map.setZoom(FOCUS_ZOOM);
        }
        openInfo(pizzeria, marker);
      },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [map, geocoded, openInfo]
  );

  // Explicit `center` always wins; otherwise re-pan/zoom to the user's
  // location whenever it's (re)set (e.g. on auto-geolocation or clicking
  // "Near Me"), without fighting the user's own panning on every render.
  const recenterTarget =
    center != null
      ? { lat: center[0], lng: center[1] }
      : userLocation
        ? { lat: userLocation.lat, lng: userLocation.lng }
        : null;
  const recenterZoom = center != null ? zoom : USER_LOCATION_ZOOM;

  return (
    <>
      {recenterTarget && (
        <MapRecenterOnChange center={recenterTarget} zoom={recenterZoom} />
      )}
      <ViewportChangeReporter onViewportChange={onViewportChange} />
      <ClusteredPizzeriaMarkers
        pizzerias={geocoded}
        selectedId={selectedId}
        onOpenInfo={handleOpenInfo}
        markersRef={markersRef}
      />
      <UserLocationMarker position={userLocation ?? null} />
    </>
  );
}

function PizzeriaMapImpl(
  props: PizzeriaMapProps,
  ref: React.Ref<PizzeriaMapHandle>
) {
  const { userLocation, center, zoom = 4 } = props;
  const initialCenter =
    center != null
      ? { lat: center[0], lng: center[1] }
      : userLocation
        ? { lat: userLocation.lat, lng: userLocation.lng }
        : DEFAULT_CENTER;
  const initialZoom = userLocation ? USER_LOCATION_ZOOM : zoom;

  if (!GOOGLE_MAPS_API_KEY) {
    return (
      <div className="h-[500px] w-full rounded border bg-gray-100 flex items-center justify-center text-sm text-gray-500 p-4 text-center">
        Map unavailable: set NEXT_PUBLIC_GOOGLE_MAPS_API_KEY (and
        NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID) to enable the Google Maps view.
      </div>
    );
  }

  return (
    <APIProvider apiKey={GOOGLE_MAPS_API_KEY}>
      {/* @vis.gl/react-google-maps's <Map> drops its `style` prop entirely
          whenever `className` is also set (see its source: `style:
          className ? undefined : combinedStyle`), so the height/width must
          be applied to a wrapping element instead of passing both props
          directly to <Map>. */}
      <div className="h-[500px] w-full rounded border overflow-hidden">
        <GoogleMap
          mapId={GOOGLE_MAPS_MAP_ID || undefined}
          defaultCenter={initialCenter}
          defaultZoom={initialZoom}
          style={{ height: "100%", width: "100%" }}
          gestureHandling="greedy"
          disableDefaultUI={false}
        >
          <MapContent {...props} handleRef={ref} />
        </GoogleMap>
      </div>
    </APIProvider>
  );
}

const PizzeriaMap = forwardRef(PizzeriaMapImpl);
export default PizzeriaMap;
