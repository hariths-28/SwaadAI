import type { Metadata, Viewport } from "next";
import { Abhaya_Libre, Berkshire_Swash, DM_Mono, DM_Sans, Noto_Sans_Devanagari } from "next/font/google";
import "./globals.css";

const dmSans = DM_Sans({ variable: "--font-dm-sans", subsets: ["latin"] });
const dmMono = DM_Mono({ variable: "--font-dm-mono", subsets: ["latin"], weight: ["400", "500"] });
const abhaya = Abhaya_Libre({ variable: "--font-abhaya", subsets: ["latin"], weight: ["400", "500", "600", "700", "800"] });
const berkshire = Berkshire_Swash({ variable: "--font-berkshire", subsets: ["latin"], weight: "400" });
const noto = Noto_Sans_Devanagari({ variable: "--font-noto-deva", subsets: ["devanagari"], weight: ["400", "500", "600", "700"] });

export const metadata: Metadata = {
  title: "swaad.ai",
  description: "aaj kya banega? Your household's morning agent: pantry, cook call, groceries.",
  applicationName: "swaad.ai",
  appleWebApp: { capable: true, title: "swaad.ai", statusBarStyle: "black-translucent" },
};

export const viewport: Viewport = {
  themeColor: "#442022",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`${dmSans.variable} ${dmMono.variable} ${abhaya.variable} ${berkshire.variable} ${noto.variable}`}
    >
      <body>{children}</body>
    </html>
  );
}
