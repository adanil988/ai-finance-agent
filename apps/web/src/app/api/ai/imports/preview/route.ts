import { proxyToBackend } from "@/lib/backend-client";

export async function POST(request: Request): Promise<Response> {
  const body = await request.text();
  return proxyToBackend("/api/v1/imports/preview", { method: "POST", body });
}
