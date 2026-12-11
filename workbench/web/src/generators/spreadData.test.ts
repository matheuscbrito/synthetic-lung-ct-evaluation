import { expect, test } from "vitest";
import { realBundle } from "../fixtures";
import { crossTable, divergingFill, jitterOf, quartiles, statusCounts } from "./spreadData";

const schema = realBundle.schema;
const items = Object.values(realBundle.items)[0];
const axes = schema.axes.map(a => a.key);

test("quartiles: linear interpolation, null when empty", () => {
  expect(quartiles([])).toBeNull();
  expect(quartiles([4, 1, 3, 2])).toEqual({ p25: 1.75, median: 2.5, p75: 3.25 });
});

test("jitterOf: stable and inside [-1, 1]", () => {
  expect(jitterOf("a")).toBe(jitterOf("a"));
  for (const id of ["a", "b", "slice-070", ""]) expect(Math.abs(jitterOf(id))).toBeLessThanOrEqual(1);
});

test("statusCounts: every item counted once", () => {
  const counts = statusCounts(items, axes[0], schema);
  expect(counts.reduce((n, c) => n + c.ids.length, 0)).toBe(items.length);
});

test("crossTable: cells partition the items; a pool fixes the grid shape", () => {
  const t = crossTable(items, axes[0], axes[1], schema);
  expect(t.cells.reduce((n, c) => n + c.ids.length, 0)).toBe(items.length);
  const one = items.slice(0, 1);
  const shaped = crossTable(one, axes[0], axes[1], schema, items);
  expect(shaped.rows).toEqual(t.rows);
  expect(shaped.cols).toEqual(t.cols);
});

test("divergingFill: neutral at zero, warm above, cool below", () => {
  expect(divergingFill(0, 2)).toBe("rgb(246, 244, 239)");
  expect(divergingFill(5, 2)).toBe("rgb(192, 57, 43)");
  expect(divergingFill(-5, 2)).toBe("rgb(47, 111, 158)");
  expect(divergingFill(null, 2)).toBe("#e9e6df");
});
