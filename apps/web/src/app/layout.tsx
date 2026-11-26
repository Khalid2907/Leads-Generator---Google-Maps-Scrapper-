import type { Metadata } from "next";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: "MapLead — Advanced Business Lead Generation & Intelligence Platform",
  description:
    "Spatial business lead discovery, adaptive quadtree search planning, provider data-policy compliance, CRM pipeline management, enrichment, and exports.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">
        {children}
      </body>
    </html>
  );
}
