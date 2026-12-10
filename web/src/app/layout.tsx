import type { Metadata, Viewport } from "next";
import { Hanken_Grotesk, Newsreader } from "next/font/google";
import "./globals.css";

// Fonts are downloaded at build time and served from our own domain
// (no request to Google from a visitor's browser, no layout shift).
// Newsreader (serif) for headings and big numbers, Hanken Grotesk for text (decision #15).
const hanken = Hanken_Grotesk({ subsets: ["latin"], variable: "--font-hanken", display: "swap" });
const newsreader = Newsreader({
  subsets: ["latin"],
  variable: "--font-newsreader",
  display: "swap",
  style: ["normal", "italic"],
  axes: ["opsz"], // optical size: the letters adjust their shapes for big vs small text
});

export const metadata: Metadata = {
  metadataBase: new URL(process.env.SITE_URL ?? "http://localhost:3000"),
  title: { default: "LeaseLens: a background check for Boston apartments", template: "%s | LeaseLens" },
  description:
    "Look up any Boston rental before you sign: code violations, housing complaints and who really owns the building, from the city's own records.",
  openGraph: { siteName: "LeaseLens", type: "website" },
};

export const viewport: Viewport = {
  themeColor: "#16140f",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`dark ${hanken.variable} ${newsreader.variable}`}>
      <body className="flex min-h-svh flex-col">
        {/* The page's lighting: drifting ember and teal glows behind everything. */}
        <div className="ambient" aria-hidden>
          <div className="grain" />
        </div>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}
