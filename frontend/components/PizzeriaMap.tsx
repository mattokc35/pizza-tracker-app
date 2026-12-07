"use client";

import "leaflet/dist/leaflet.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";

import L from "leaflet";
// leaflet.markercluster v2 is a pure-ESM rewrite that no longer monkey-patches
// `L` with `L.markerClusterGroup()` (that was the v1 UMD build's behavior);
// it exports the class directly instead.
import { MarkerClusterGroup } from "leaflet.markercluster";
import { useEffect } from "react";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";

import type { Pizzeria } from "@/lib/api";
import { formatDistance } from "@/lib/format";

// Leaflet's default marker icon references image assets by relative path,
// which breaks under most bundlers (including Next.js). Point it at the
// CDN-hosted images instead of trying to bundle them.
const DEFAULT_ICON = L.icon({
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

const USER_ICON = L.divIcon({
  className: "",
  html: '<div style="background:#2563eb;border:2px solid white;border-radius:9999px;width:16px;height:16px;box-shadow:0 0 0 2px #2563eb55"></div>',
  iconSize: [16, 16],
  iconAnchor: [8, 8],
});

interface GeocodedPizzeria extends Pizzeria {
  lat: number;
  lng: number;
}

/** Renders pizzeria pins in a clustered layer (leaflet.markercluster) rather
 * than as plain react-leaflet <Marker>s, so dense areas collapse into
 * count badges instead of overlapping pins. */
function ClusteredPizzeriaMarkers({ pizzerias }: { pizzerias: GeocodedPizzeria[] }) {
  const map = useMap();

  useEffect(() => {
    const clusterGroup = new MarkerClusterGroup();

    for (const pizzeria of pizzerias) {
      const marker = L.marker([pizzeria.lat, pizzeria.lng], { icon: DEFAULT_ICON });
      const distanceLabel =
        pizzeria.distance_miles != null
          ? `<p>${formatDistance(pizzeria.distance_miles)}</p>`
          : "";
      marker.bindPopup(
        `<strong>${pizzeria.name}</strong>${
          pizzeria.address ? `<p>${pizzeria.address}</p>` : ""
        }${distanceLabel}`
      );
      clusterGroup.addLayer(marker);
    }

    // leaflet.markercluster v2 ships its own TypeScript types written against
    // Leaflet's newer (v2-beta) type style, which don't structurally match
    // the stable @types/leaflet (DefinitelyTyped) definitions used for our
    // pinned leaflet@1.9.x — the runtime API (addLayer/removeLayer) is
    // identical to any other Layer, so this cast just bridges the two type
    // sources.
    const layer = clusterGroup as unknown as L.Layer;
    map.addLayer(layer);
    return () => {
      map.removeLayer(layer);
    };
  }, [map, pizzerias]);

  return null;
}

interface PizzeriaMapProps {
  pizzerias: Pizzeria[];
  userLocation?: { lat: number; lng: number } | null;
  center?: [number, number];
  zoom?: number;
}

const DEFAULT_CENTER: [number, number] = [39.8283, -98.5795];

export default function PizzeriaMap({
  pizzerias,
  userLocation,
  center,
  zoom = 4,
}: PizzeriaMapProps) {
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
      style={{ height: "500px", width: "100%" }}
      className="rounded border"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ClusteredPizzeriaMarkers pizzerias={geocoded} />
      {userLocation && (
        <Marker position={[userLocation.lat, userLocation.lng]} icon={USER_ICON}>
          <Popup>You are here</Popup>
        </Marker>
      )}
    </MapContainer>
  );
}
