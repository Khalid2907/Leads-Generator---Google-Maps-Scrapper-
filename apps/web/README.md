# MapLead Web Frontend (`apps/web`)

Next.js (App Router) + TypeScript + Tailwind CSS v4 frontend for MapLead.

## Features
- **10 Navigation Sections**: Dashboard, Discover Leads, My Leads, Search Projects, Maps, Enrichment, Analytics, Exports, Team, Settings.
- **Interactive Quadtree Map**: Plots circular geographic search areas, planned adaptive quadtree cells, and business markers using either `@vis.gl/react-google-maps` (`AdvancedMarker` + `google.maps.Circle` / `Rectangle`) when `NEXT_PUBLIC_GOOGLE_MAPS_BROWSER_KEY` is provided, or a zero-key vector geospatial canvas fallback.
- **Provider Data Policy UI**: Displays field-group retention, TTLs, attribution, and export compliance notices.

## Commands

```bash
npm install
npm run typecheck
npm run build
npm run dev
```
