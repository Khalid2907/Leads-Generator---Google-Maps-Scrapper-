import type { NextConfig } from "next";

const directApi = process.env.NEXT_PUBLIC_API_URL;
const backend = process.env.BACKEND_INTERNAL_URL;
const stagingToken = process.env.STAGING_GATEWAY_TOKEN;

function validateOrigin(name: string, value: string, httpsOnly: boolean) {
  let origin: URL;
  try {
    origin = new URL(value);
  } catch {
    throw new Error(`${name} must be an absolute API origin`);
  }
  if (
    (origin.protocol !== "https:" && (httpsOnly || origin.protocol !== "http:")) ||
    origin.username || origin.password || origin.pathname !== "/" || origin.search || origin.hash
  ) {
    throw new Error(`${name} must be an API origin without credentials, a path, or a query`);
  }
}

if (directApi) validateOrigin("NEXT_PUBLIC_API_URL", directApi, process.env.VERCEL === "1");
if (backend) validateOrigin("BACKEND_INTERNAL_URL", backend, process.env.VERCEL === "1");
if (stagingToken && (!backend || directApi || stagingToken.length < 32)) {
  throw new Error("Staging requires BACKEND_INTERNAL_URL, a gateway token of at least 32 characters, and same-origin API requests");
}
if (process.env.VERCEL === "1" && (!backend || !stagingToken)) {
  throw new Error("Vercel deployment requires BACKEND_INTERNAL_URL and STAGING_GATEWAY_TOKEN for protected staging");
}

const nextConfig: NextConfig = { reactStrictMode: true };

export default nextConfig;
