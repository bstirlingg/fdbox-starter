import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Forward Deployed in a Box — Gullwing Energy",
  description:
    "Simulated forward-deployed AI engagement for the fictional Gullwing Energy retailer.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-background text-foreground">
        <div
          role="status"
          className="border-b border-amber-300/60 bg-amber-50 px-4 py-2 text-center text-sm text-amber-950"
        >
          Simulated engagement — Gullwing Energy is fictional and all data is synthetic.
        </div>
        {children}
      </body>
    </html>
  );
}
