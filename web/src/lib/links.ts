// URL helpers shared by server and client code.
// Kept out of "use client" files: a server component can't call a function
// exported from a client module (it only gets a reference, not the code).

export function buildingHref(hit: { lot_id: string; unit: string | null }) {
  return `/building/${hit.lot_id}${hit.unit ? `?unit=${encodeURIComponent(hit.unit)}` : ""}`;
}
