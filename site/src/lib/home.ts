// The home page's fixed text that more than one place needs: its metadata, the JSON-LD
// and the Monkey SMP season date (the tests read them from here too).
import { CANONICAL, SITE_ORIGIN } from "@/lib/site";

// The one Person entity all of Lorenzo's sites point at by @id, so search engines and AI
// assistants connect this server to his other projects.
const PERSON = {
  "@type": "Person",
  "@id": "https://lscaturchio.xyz/#person",
  name: "Lorenzo Scaturchio",
  url: "https://lscaturchio.xyz",
  sameAs: ["https://github.com/gr8monk3ys", "https://linkedin.com/in/lorenzo-scaturchio"],
};

export const TITLE = "Chill Gamers: a friendly co-op and PvE Discord server";
export const DESCRIPTION =
  "A small, friendly Discord server for co-op and PvE games: Risk of Rain 2, Gears of War, Overwatch, Marvel Rivals and Minecraft. Mostly evenings, US Pacific.";
export const SHARE =
  "A small co-op and PvE Discord server. Risk of Rain 2, Gears of War, Overwatch, Minecraft and a few more, mostly in voice in the evenings, US Pacific time.";
export const OG_ALT = "Chill gamers. No tryhards, no toxicity. Server banner listing the games we play.";

// When the Monkey SMP relaunch, Season 1, opens (Sat 30 Jan 2027, 5 PM Pacific; LAUNCH_AT in the SMP
// repo's site/config.json). home.test.ts fails two weeks after this date, so it can't go stale quietly.
export const SEASON_START = "2027-01-31T01:00:00Z";
/** The same day written out, for sentences. llms.txt repeats it. */
export const SEASON_DAY = "Saturday 30 January 2027";
export const SEASON_TEXT = "Season 1 · Sat\u00a030\u00a0Jan, 5\u00a0PM\u00a0Pacific";

export const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": `${CANONICAL}#org`,
      name: "Chill Gamers",
      url: CANONICAL,
      logo: `${SITE_ORIGIN}/img/server-icon.png`,
      description:
        "A small, friendly Discord server for co-op and PvE games. People are mostly in voice in the evenings, US Pacific time.",
      founder: { "@id": PERSON["@id"] },
    },
    {
      "@type": "WebSite",
      "@id": `${CANONICAL}#website`,
      name: "Chill Gamers",
      url: CANONICAL,
      inLanguage: "en",
      publisher: { "@id": `${CANONICAL}#org` },
    },
    PERSON,
  ],
};
