import { proxyToBackend } from "@/lib/backend-client";

export async function PATCH(
  request: Request,
  context: { params: Promise<{ jobId: string; recommendationId: string }> },
): Promise<Response> {
  const { jobId, recommendationId } = await context.params;
  const body = await request.text();
  return proxyToBackend(
    `/api/v1/analysis/${encodeURIComponent(jobId)}/recommendations/${encodeURIComponent(recommendationId)}`,
    { method: "PATCH", body },
  );
}
