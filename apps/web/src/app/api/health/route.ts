import type { HealthResponse } from "@ai-finance/shared-contracts";
import { NextResponse } from "next/server";

interface WebHealthResponse extends HealthResponse {
  backend_configured: boolean;
}

export async function GET(): Promise<NextResponse<WebHealthResponse>> {
  try {
    const payload: WebHealthResponse = {
      status: "ok",
      service: "web",
      version: "0.1.0",
      environment: process.env.NODE_ENV ?? "development",
      timestamp: new Date().toISOString(),
      backend_configured: Boolean(process.env.BACKEND_INTERNAL_URL ?? process.env.BACKEND_BASE_URL),
    };

    return NextResponse.json(payload, { status: 200 });
  } catch (error) {
    console.error("Health check handler failed", error);
    return NextResponse.json(
      {
        status: "error",
        service: "web",
        version: "0.1.0",
        environment: process.env.NODE_ENV ?? "development",
        timestamp: new Date().toISOString(),
        backend_configured: false,
      },
      { status: 500 },
    );
  }
}
