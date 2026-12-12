import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

export const metadata: Metadata = {
  title: "HireLens AI — Resume evaluation for hiring teams",
  description: "Collect candidate resumes, evaluate key qualities, and match candidates against your job requirements.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="bg-mist font-sans text-ink dark:bg-[#0b1514] dark:text-white">
        <script
          dangerouslySetInnerHTML={{
            __html: "try{if(localStorage.getItem('hirelens_theme')==='dark')document.documentElement.classList.add('dark')}catch(e){}",
          }}
        />
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
