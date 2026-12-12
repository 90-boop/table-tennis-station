import type { Metadata, Viewport } from "next";
import "./globals.css";
import "./effects.css";
import "./maximalist.css";

export const metadata: Metadata = {
  title: "Table Tennis Station",
  applicationName: "Table Tennis Station",
  description: "Find local players, manage tournaments, follow live scores, and keep your club match records in one place.",
  appleWebApp: { capable: true, title: "Table Tennis Station", statusBarStyle: "black-translucent" },
  icons: { icon: "/logo.webp" }
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  themeColor: "#080809"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
