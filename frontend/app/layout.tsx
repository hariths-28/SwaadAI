import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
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
  title: "Swaad.ai",
  description: "Your household cook's AI kitchen assistant",
};

const NAV = [
  { href: "/", label: "आज · Today" },
  { href: "/pantry", label: "राशन · Pantry" },
  { href: "/orders", label: "ऑर्डर · Orders" },
  { href: "/settings", label: "नियम · Rules" },
  { href: "/trace", label: "Trace" },
  { href: "/results", label: "Results" },
  { href: "/call", label: "📞 Cook call" },
];

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <nav className="flex flex-wrap gap-4 border-b px-4 py-3 text-sm">
          <span className="font-semibold">Swaad.ai</span>
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} className="hover:underline">
              {n.label}
            </Link>
          ))}
        </nav>
        <main className="flex-1 p-4">{children}</main>
      </body>
    </html>
  );
}
