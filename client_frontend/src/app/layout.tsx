import type { Metadata } from "next";

import { Providers } from "@/components/providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "Level 10 · EOS Meetings",
  description: "Scorecard, Rocks, To-Dos, Issues and the weekly Level 10 Meeting",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-muted/40 antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
