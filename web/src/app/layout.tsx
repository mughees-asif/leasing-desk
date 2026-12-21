import type { Metadata } from "next";
import "@fontsource-variable/readex-pro";
import "./globals.css";

export const metadata: Metadata = {
  title: "Leasing Desk",
  description: "Turn a rental enquiry into a checked shortlist and a drafted reply.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
