"use client";

import { useId } from "react";

/**
 * HireLens AI logo mark.
 *
 * The mark combines a bold "H" for HireLens with a mint lens ring over its
 * crossbar. The deep ink-to-teal tile keeps it visible on light, dark and
 * photographic backgrounds, while the simple geometry stays legible at
 * favicon size.
 */
export function LogoMark({ className = "h-10 w-10" }: { className?: string }) {
  const rawId = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const gradientId = `hirelens-logo-${rawId}`;
  const lensGradientId = `hirelens-lens-${rawId}`;

  return (
    <svg
      viewBox="0 0 48 48"
      className={`${className} shrink-0 drop-shadow-[0_8px_18px_rgba(8,89,77,0.28)]`}
      role="img"
      aria-label="HireLens AI logo"
    >
      <defs>
        <linearGradient id={gradientId} x1="6" y1="4" x2="43" y2="45" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#12332c" />
          <stop offset="0.52" stopColor="#0b7263" />
          <stop offset="1" stopColor="#064e43" />
        </linearGradient>
        <radialGradient id={lensGradientId} cx="0.38" cy="0.32" r="0.85">
          <stop offset="0" stopColor="#1b8a76" />
          <stop offset="1" stopColor="#073f36" />
        </radialGradient>
      </defs>

      <rect x="2" y="2" width="44" height="44" rx="13" fill={`url(#${gradientId})`} />
      <rect x="2.75" y="2.75" width="42.5" height="42.5" rx="12.25" fill="none" stroke="#ffffff" strokeOpacity="0.18" />

      {/* H monogram */}
      <path
        d="M14.5 13.5v21M33.5 13.5v21M14.5 24h19"
        fill="none"
        stroke="#ffffff"
        strokeWidth="5"
        strokeLinecap="round"
      />

      {/* Lens over the H crossbar */}
      <circle cx="24" cy="24" r="8" fill={`url(#${lensGradientId})`} stroke="#5eead4" strokeWidth="3" />
      <circle cx="24" cy="24" r="2.35" fill="#ccfbf1" />
      <circle cx="21.7" cy="21.5" r="1.15" fill="#ffffff" fillOpacity="0.9" />

      {/* Small focus point */}
      <circle cx="37.5" cy="11.5" r="1.8" fill="#5eead4" />
    </svg>
  );
}

export function Logo({
  compact = false,
  light = false,
  size = "md",
}: {
  compact?: boolean;
  light?: boolean;
  size?: "md" | "lg";
}) {
  const large = size === "lg";

  return (
    <span className={`inline-flex items-center ${large ? "gap-3" : "gap-2.5"}`}>
      <LogoMark className={large ? "h-12 w-12" : "h-10 w-10"} />
      {!compact && (
        <span
          className={`${large ? "text-[21px]" : "text-[17px]"} font-semibold leading-none tracking-[-0.025em] ${
            light ? "text-white" : "text-ink dark:text-white"
          }`}
        >
          HireLens <span className={light ? "text-teal-300" : "text-accent dark:text-teal-300"}>AI</span>
        </span>
      )}
    </span>
  );
}
