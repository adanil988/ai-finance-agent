import { proxyToBackend } from "@/lib/backend-client";

export async function POST(
  request: Request,
  context: { params: Promise<{ jobId: string }> },
): Promise<Response> {
  const { jobId } = await context.params;
  const body = await request.text();
  return proxyToBackend(`/api/v1/analysis/${encodeURIComponent(jobId)}/clarifications`, {
    method: "POST",
    body,
  });
}
