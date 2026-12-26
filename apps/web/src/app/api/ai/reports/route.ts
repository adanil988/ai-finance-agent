import { proxyToBackend } from "@/lib/backend-client";

export async function GET(): Promise<Response> {
  return proxyToBackend("/api/v1/reports", { method: "GET" });
}

export async function POST(request: Request): Promise<Response> {
  const body = await request.text();
  return proxyToBackend("/api/v1/reports", { method: "POST", body });
}
