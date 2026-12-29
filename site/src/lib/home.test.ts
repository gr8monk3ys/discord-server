// The home page's hard-coded Monkey SMP date. It goes stale on its own, so this test fails once the
// date is well past and someone has to move it to the next season or take the line out.
import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { SEASON_DAY, SEASON_START, SEASON_TEXT } from "./home";

const GRACE_DAYS = 14; // "is open" stays true for a while after the opening

test("the Monkey SMP season date is not stale", () => {
  const start = Date.parse(SEASON_START);
  expect(Number.isNaN(start)).toBe(false);
  const pastDays = (Date.now() - start) / (24 * 60 * 60 * 1000);
  expect(
    pastDays,
    `SEASON_START (${SEASON_START}) in src/lib/home.ts is ${Math.floor(pastDays)} days past. ` +
      "Set it to the next season's opening, or take the season line off the home page.",
  ).toBeLessThan(GRACE_DAYS);
});

test("the season text names the same day as the date, in Pacific time", () => {
  const day = new Intl.DateTimeFormat("en-US", { timeZone: "America/Los_Angeles", weekday: "short", day: "numeric", month: "short" })
    .formatToParts(new Date(SEASON_START));
  const part = (type: string) => day.find((p) => p.type === type)?.value;
  expect(SEASON_TEXT.replace(/ /g, " ")).toContain(`${part("weekday")} ${part("day")} ${part("month")}`);
});

test("the written-out day is the same date, and llms.txt repeats it", () => {
  const day = new Intl.DateTimeFormat("en-US", { timeZone: "America/Los_Angeles", weekday: "long", day: "numeric", month: "long", year: "numeric" })
    .formatToParts(new Date(SEASON_START));
  const part = (type: string) => day.find((p) => p.type === type)?.value;
  expect(SEASON_DAY).toBe(`${part("weekday")} ${part("day")} ${part("month")} ${part("year")}`);
  expect(readFileSync("public/llms.txt", "utf8")).toContain(`Season 1 opens on ${SEASON_DAY}`);
});
