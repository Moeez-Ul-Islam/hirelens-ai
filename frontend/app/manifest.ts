import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "HireLens AI",
    short_name: "HireLens",
    description: "Evidence based resume evaluation and job match scores for hiring teams.",
    start_url: "/",
    display: "standalone",
    background_color: "#081211",
    theme_color: "#0b7263",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
    ],
  };
}
