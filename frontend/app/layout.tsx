import type { Metadata } from "next";
import { Inter } from "next/font/google";
import type { ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
export const metadata: Metadata = {
  title: "HireLens AI — Resume evaluation for hiring teams",
  description: "Collect candidate resumes, evaluate key qualities, and match candidates against your job requirements.",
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
