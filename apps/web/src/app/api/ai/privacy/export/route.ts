import { proxyToBackend } from "@/lib/backend-client";

export async function GET(): Promise<Response> {
  return proxyToBackend("/api/v1/privacy/export", { method: "GET" });
}
