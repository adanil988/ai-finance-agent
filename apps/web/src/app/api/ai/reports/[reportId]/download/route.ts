import { proxyToBackend } from "@/lib/backend-client";

export async function GET(
  request: Request,
  context: { params: Promise<{ reportId: string }> },
): Promise<Response> {
  const { reportId } = await context.params;
  const url = new URL(request.url);
  const token = url.searchParams.get("token");
  const query = token ? `?token=${encodeURIComponent(token)}` : "";
  return proxyToBackend(`/api/v1/reports/${encodeURIComponent(reportId)}/download${query}`, {
    method: "GET",
  });
}
