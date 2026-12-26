import type { Geometry, Position } from "geojson";

const LUCERNE: Position = [8.31, 47.05];
const FARTHEST_DELAY_MS = 2100;
const RADIANS = Math.PI / 180;

/** Share of half the globe between two points, from 0 to 1. */
function distance(from: Position, to: Position): number {
  const [fromLon = 0, fromLat = 0] = from;
  const [toLon = 0, toLat = 0] = to;
  const cosine =
    Math.sin(fromLat * RADIANS) * Math.sin(toLat * RADIANS) +
    Math.cos(fromLat * RADIANS) *
      Math.cos(toLat * RADIANS) *
      Math.cos((toLon - fromLon) * RADIANS);
  return Math.acos(Math.min(1, Math.max(-1, cosine))) / Math.PI;
}

function middle(ring: Position[]): Position {
  const sum = ring.reduce<[number, number]>(
    ([lon, lat], [pointLon = 0, pointLat = 0]) => [
      lon + pointLon,
      lat + pointLat,
    ],
    [0, 0],
  );
  return [sum[0] / ring.length, sum[1] / ring.length];
}

/**
 * How long a country waits before it fills in, when the map fills in outwards
 * from Lucerne, where the project is hosted. A country is measured from the
 * middle of its most detailed landmass, so far-off islands do not count.
 */
export function arrivalDelay(geometry: Geometry): number {
  const polygons =
    geometry.type === "Polygon"
      ? [geometry.coordinates]
      : geometry.type === "MultiPolygon"
        ? geometry.coordinates
        : [];
  const mainland = polygons
    .map(([outline = []]) => outline)
    .reduce<Position[]>(
      (longest, outline) =>
        outline.length > longest.length ? outline : longest,
      [],
    );
  if (mainland.length === 0) return 0;
  return Math.round(distance(LUCERNE, middle(mainland)) * FARTHEST_DELAY_MS);
}
