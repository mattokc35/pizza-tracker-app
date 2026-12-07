"use client";

import "leaflet/dist/leaflet.css";

import L from "leaflet";
// leaflet.markercluster v2 is a pure-ESM rewrite that no longer monkey-patches
// `L` with `L.markerClusterGroup()` (that was the v1 UMD build's behavior);
// it exports the class directly instead.
import { MarkerClusterGroup } from "leaflet.markercluster";
import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
} from "react";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";

import type { Pizzeria } from "@/lib/api";
import { formatAverageRating, formatDistance, formatRatingBadge } from "@/lib/format";
import { ratingBadgeColor } from "@/lib/mapPins";

// CARTO retired its anonymous/keyless `basemaps.cartocdn.com` tiles (they now
// render an "API KEY REQUIRED" watermark unless a CARTO account is linked).
// Esri's public "World Street Map" is the closest free, no-API-key/no-billing
// stand-in for a classic Google/Apple Maps look: it has street names,
// neighborhood/place labels, parks (green), and rivers/water (blue) baked
// into a single tile layer, unlike the earlier muted "Light Gray Canvas"
// base+reference pair, which only drew faint unlabeled roads.
const TILE_URL =
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";
const TILE_ATTRIBUTION =
  "Esri, HERE, Garmin, USGS, Intermap, INCREMENT P, NRCan, Esri Japan, METI, " +
  "Esri China (Hong Kong), Esri Korea, Esri (Thailand), NGCC, &copy; " +
  '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, and the GIS User Community';
// Esri's service technically supports zoom levels up to 23, but it's only
// actually got imagery cached that deep in a handful of dense city centers;
// most areas run out of real tiles well before that and Esri serves a "Map
// data not available" placeholder tile once you zoom past what it has. 19
// is the commonly-documented safe ceiling for this service — capping both
// the overall map zoom and the tile layer's native zoom there means Leaflet
// upscales the last real tile instead of requesting one that doesn't exist.
const MAX_ZOOM = 19;

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function pizzeriaIcon(pizzeria: Pizzeria, isSelected: boolean): L.DivIcon {
  const color = ratingBadgeColor(pizzeria.average_rating);
  const size = isSelected ? 38 : 32;
  const ring = isSelected
    ? "0 0 0 3px rgba(37,99,235,0.6)"
    : "0 1px 4px rgba(0,0,0,0.35)";
  return L.divIcon({
    className: "",
    html: `<div style="
        width:${size}px;height:${size}px;border-radius:9999px;
        background:${color};color:#fff;font-weight:600;
        font-size:${isSelected ? 13 : 11}px;display:flex;align-items:center;
        justify-content:center;border:2px solid #fff;box-shadow:${ring};
        font-family:system-ui,-apple-system,sans-serif;">
        ${escapeHtml(formatRatingBadge(pizzeria.average_rating))}
      </div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2],
  });
}

const USER_ICON = L.divIcon({
  className: "",
  html: '<div style="background:#2563eb;border:2px solid white;border-radius:9999px;width:16px;height:16px;box-shadow:0 0 0 2px #2563eb55"></div>',
  iconSize: [16, 16],
  iconAnchor: [8, 8],
});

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

interface ClusteredPizzeriaMarkersProps {
  pizzerias: GeocodedPizzeria[];
  selectedId?: string | null;
  onSelect?: (id: string) => void;
  clusterGroupRef: React.MutableRefObject<MarkerClusterGroup | null>;
  markersRef: React.MutableRefObject<Map<string, L.Marker>>;
}

/** Renders pizzeria pins in a clustered layer (leaflet.markercluster) rather
 * than as plain react-leaflet <Marker>s, so dense areas collapse into
 * count badges instead of overlapping pins. */
function ClusteredPizzeriaMarkers({
  pizzerias,
  selectedId,
  onSelect,
  clusterGroupRef,
  markersRef,
}: ClusteredPizzeriaMarkersProps) {
  const map = useMap();

  useEffect(() => {
    const clusterGroup = new MarkerClusterGroup({
      // Beli-style circular count badge for clusters, matching the
      // individual pin design instead of markercluster's default squares.
      iconCreateFunction: (cluster) => {
        const count = cluster.getChildCount();
        const size = count >= 50 ? 48 : count >= 10 ? 42 : 36;
        return L.divIcon({
          className: "",
          html: `<div style="
              width:${size}px;height:${size}px;border-radius:9999px;
              background:#1f2937;color:#fff;font-weight:600;font-size:13px;
              display:flex;align-items:center;justify-content:center;
              border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.35);
              font-family:system-ui,-apple-system,sans-serif;">
              ${count}
            </div>`,
          iconSize: [size, size],
        }) as unknown as L.Icon;
      },
    });

    const markers = markersRef.current;
    markers.clear();

    for (const pizzeria of pizzerias) {
      const marker = L.marker([pizzeria.lat, pizzeria.lng], {
        icon: pizzeriaIcon(pizzeria, pizzeria.id === selectedId),
      });
      marker.bindPopup(pizzeriaPopupHtml(pizzeria));
      marker.on("click", () => onSelect?.(pizzeria.id));
      markers.set(pizzeria.id, marker);
      clusterGroup.addLayer(marker as unknown as L.Marker);
    }

    // leaflet.markercluster v2 ships its own TypeScript types written against
    // Leaflet's newer (v2-beta) type style, which don't structurally match
    // the stable @types/leaflet (DefinitelyTyped) definitions used for our
    // pinned leaflet@1.9.x — the runtime API (addLayer/removeLayer) is
    // identical to any other Layer, so this cast just bridges the two type
    // sources.
    const layer = clusterGroup as unknown as L.Layer;
    map.addLayer(layer);
    clusterGroupRef.current = clusterGroup;

    return () => {
      map.removeLayer(layer);
      clusterGroupRef.current = null;
      markers.clear();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, pizzerias]);

  // Re-selecting (without re-creating all markers/the cluster group) just
  // swaps icons so the previously selected pin reverts to its normal size.
  useEffect(() => {
    markersRef.current.forEach((marker, id) => {
      const pizzeria = pizzerias.find((p) => p.id === id);
      if (pizzeria) {
        marker.setIcon(pizzeriaIcon(pizzeria, id === selectedId));
      }
    });
  }, [selectedId, pizzerias, markersRef]);

  return null;
}

/** Captures the underlying Leaflet map instance for imperative use (panning
 * to/opening a marker's popup from outside the MapContainer tree, e.g. when
 * a list item below the map is clicked). */
function MapInstanceCapture({ onMap }: { onMap: (map: L.Map) => void }) {
  const map = useMap();
  useEffect(() => {
    onMap(map);
  }, [map, onMap]);
  return null;
}

export interface PizzeriaMapHandle {
  /** Pans/zooms to and opens the popup for the given pizzeria's pin,
   * breaking open its cluster first if needed. No-op if not found/geocoded. */
  focusPizzeria: (id: string) => void;
}

interface PizzeriaMapProps {
  pizzerias: Pizzeria[];
  userLocation?: { lat: number; lng: number } | null;
  center?: [number, number];
  zoom?: number;
  selectedId?: string | null;
  onSelectPizzeria?: (id: string) => void;
}

const DEFAULT_CENTER: [number, number] = [39.8283, -98.5795];

function PizzeriaMapImpl(
  {
    pizzerias,
    userLocation,
    center,
    zoom = 4,
    selectedId,
    onSelectPizzeria,
  }: PizzeriaMapProps,
  ref: React.Ref<PizzeriaMapHandle>
) {
  const mapInstanceRef = useRef<L.Map | null>(null);
  const clusterGroupRef = useRef<MarkerClusterGroup | null>(null);
  const markersRef = useRef<Map<string, L.Marker>>(new Map());

  const handleMap = useCallback((map: L.Map) => {
    mapInstanceRef.current = map;
  }, []);

  useImperativeHandle(
    ref,
    () => ({
      focusPizzeria(id: string) {
        const marker = markersRef.current.get(id);
        const map = mapInstanceRef.current;
        const clusterGroup = clusterGroupRef.current;
        if (!marker || !map) return;
        if (clusterGroup) {
          clusterGroup.zoomToShowLayer(marker as unknown as never, () => {
            marker.openPopup();
          });
        } else {
          map.setView(marker.getLatLng(), Math.max(map.getZoom(), 15));
          marker.openPopup();
        }
      },
    }),
    []
  );

  const geocoded = pizzerias.filter(
    (p): p is GeocodedPizzeria => p.lat != null && p.lng != null
  );
  const mapCenter: [number, number] =
    center ??
    (userLocation ? [userLocation.lat, userLocation.lng] : DEFAULT_CENTER);

  return (
    <MapContainer
      center={mapCenter}
      zoom={userLocation ? 13 : zoom}
      maxZoom={MAX_ZOOM}
      style={{ height: "500px", width: "100%" }}
      className="rounded border"
    >
      <TileLayer
        attribution={TILE_ATTRIBUTION}
        url={TILE_URL}
        maxZoom={MAX_ZOOM}
        maxNativeZoom={MAX_ZOOM}
      />
      <MapInstanceCapture onMap={handleMap} />
      <ClusteredPizzeriaMarkers
        pizzerias={geocoded}
        selectedId={selectedId}
        onSelect={onSelectPizzeria}
        clusterGroupRef={clusterGroupRef}
        markersRef={markersRef}
      />
      {userLocation && (
        <Marker position={[userLocation.lat, userLocation.lng]} icon={USER_ICON}>
          <Popup>You are here</Popup>
        </Marker>
      )}
    </MapContainer>
  );
}

const PizzeriaMap = forwardRef(PizzeriaMapImpl);
export default PizzeriaMap;
