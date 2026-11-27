import type { NextRequest } from "next/server";

const responseHeaders = [
  "Content-Type",
  "Content-Disposition",
  "X-Request-ID",
  "X-Export-Id",
  "X-Export-Row-Count",
  "X-Export-Excluded-Columns",
];

type RouteContext = { params: Promise<{ path: string[] }> };

async function proxy(request: NextRequest, { params }: RouteContext) {
  const origin = request.headers.get("Origin");
  const host = request.headers.get("Host");
  const incomingOrigin = host ? `${request.nextUrl.protocol}//${host}` : request.nextUrl.origin;
  if (request.method !== "GET" && origin && origin !== incomingOrigin) {
    return Response.json(
      { error: { code: "forbidden_origin", message: "Use the MAPLEAD web origin" } },
      { status: 403 },
    );
  }
  const backend = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8088";
  const { path } = await params;
  if (path.some((segment) => segment === "." || segment === ".." || !/^[a-zA-Z0-9_-]+$/.test(segment))) {
    return new Response(null, { status: 404 });
  }

  const upstreamUrl = new URL(`/api/v1/${path.join("/")}`, backend);
  upstreamUrl.search = request.nextUrl.search;
  const headers = new Headers();
  const contentType = request.headers.get("Content-Type");
  if (contentType) headers.set("Content-Type", contentType);
  const gatewayToken = process.env.STAGING_GATEWAY_TOKEN;
  if (gatewayToken) headers.set("X-MapLead-Gateway-Token", gatewayToken);

  try {
    const upstream = await fetch(upstreamUrl, {
      method: request.method,
      headers,
      body: request.body ? await request.arrayBuffer() : undefined,
      cache: "no-store",
      redirect: "error",
      signal: request.signal,
    });
    const outgoingHeaders = new Headers({ "Cache-Control": "no-store" });
    for (const name of responseHeaders) {
      const value = upstream.headers.get(name);
      if (value !== null) outgoingHeaders.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers: outgoingHeaders });
  } catch {
    return Response.json(
      { error: { code: "backend_unavailable", message: "The MAPLEAD API is unavailable" } },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH, proxy as DELETE };
