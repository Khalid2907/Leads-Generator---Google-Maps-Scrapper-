import { MapLeadPlatform } from "@/components/platform/MapLeadPlatform";
import type { NavSection } from "@/components/layout/AppShell";

const SECTION_KEYS: NavSection[] = [
  "dashboard",
  "discover",
  "leads",
  "projects",
  "maps",
  "enrichment",
  "analytics",
  "exports",
  "team",
  "settings",
];

export function generateStaticParams() {
  return SECTION_KEYS.map((section) => ({ section }));
}

export default async function SectionPage({
  params,
}: {
  params: Promise<{ section: string }>;
}) {
  const { section } = await params;
  const resolved: NavSection = SECTION_KEYS.includes(section as NavSection)
    ? (section as NavSection)
    : "discover";

  return <MapLeadPlatform initialSection={resolved} />;
}
