import type { MetadataRoute } from "next";
import { CANONICAL } from "@/lib/site";

// The home page is the only page meant for search results.
export default function sitemap(): MetadataRoute.Sitemap {
  return [{ url: CANONICAL, lastModified: new Date() }];
}
