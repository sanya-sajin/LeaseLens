// The complaint categories built by the pipeline (vars.categories in
// transform/dbt_project.yml), with the words the site uses for them.
export const CATEGORIES = [
  { key: "heat", label: "Heat" },
  { key: "pests", label: "Pests" },
  { key: "mold_water", label: "Mold & water" },
  { key: "fire_safety", label: "Fire safety" },
  { key: "structural", label: "Structural" },
  { key: "electrical", label: "Electrical" },
  { key: "living_conditions", label: "Living conditions" },
  { key: "trash", label: "Trash" },
  { key: "permits", label: "Permits" },
] as const;

export type CategoryKey = (typeof CATEGORIES)[number]["key"];
