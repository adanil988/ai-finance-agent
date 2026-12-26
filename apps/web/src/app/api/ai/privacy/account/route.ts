import { proxyToBackend } from "@/lib/backend-client";

export async function DELETE(): Promise<Response> {
  return proxyToBackend("/api/v1/privacy/account", { method: "DELETE" });
}
