import type { MetadataRoute } from "next";
import { AI_CRAWLERS, CANONICAL } from "@/lib/site";

// The route handlers are not pages; /appeal, /join and /linked-role carry their own noindex.
const DISALLOW = ["/api/"];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      { userAgent: "*", allow: "/", disallow: DISALLOW },
      // A bot that matches a named group ignores "*", so this group repeats the Disallow.
      { userAgent: AI_CRAWLERS, allow: "/", disallow: DISALLOW },
    ],
    sitemap: `${CANONICAL}sitemap.xml`,
  };
}
