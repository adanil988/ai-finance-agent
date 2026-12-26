import { proxyToBackend } from "@/lib/backend-client";

export async function POST(
  _request: Request,
  context: { params: Promise<{ jobId: string }> },
): Promise<Response> {
  const { jobId } = await context.params;
  return proxyToBackend(`/api/v1/analysis/${encodeURIComponent(jobId)}/cancel`, {
    method: "POST",
  });
}
