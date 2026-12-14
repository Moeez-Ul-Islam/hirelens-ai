import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import type { ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL("https://hrtools-tan.vercel.app"),
  title: "HireLens AI — Resume evaluation for hiring teams",
  description: "Collect candidate resumes, evaluate key qualities, and match candidates against your job requirements.",
  applicationName: "HireLens AI",
  icons: {
    icon: [
      { url: "/icon.svg", type: "image/svg+xml" },
      { url: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    shortcut: "/icon.svg",
    apple: [{ url: "/apple-icon.png", sizes: "180x180", type: "image/png" }],
  },
  manifest: "/manifest.webmanifest",
  openGraph: {
    title: "HireLens AI — Resume evaluation for hiring teams",
    description: "Evidence based resume evaluation and job match scores for hiring teams.",
    siteName: "HireLens AI",
    type: "website",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "HireLens AI logo" }],
  },
  twitter: {
    card: "summary_large_image",
    title: "HireLens AI — Resume evaluation for hiring teams",
    description: "Evidence based resume evaluation and job match scores for hiring teams.",
    images: ["/og-image.png"],
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f5f8f7" },
    { media: "(prefers-color-scheme: dark)", color: "#081211" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={inter.variable}>
      <body className="min-h-screen font-sans text-ink dark:text-white">
        <script dangerouslySetInnerHTML={{ __html: "try{if(localStorage.getItem('hirelens_theme')==='dark')document.documentElement.classList.add('dark')}catch(e){}" }} />
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
