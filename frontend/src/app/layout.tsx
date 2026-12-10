import type { Metadata } from "next";
import "./globals.css";
import "./effects.css";
import "./maximalist.css";

export const metadata: Metadata = {
  title: "Table Tennis Station",
  description: "A home for every player, match and achievement.",
  icons: { icon: "/logo.webp" }
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
