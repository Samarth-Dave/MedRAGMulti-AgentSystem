import { NextResponse } from "next/server";
import {
  mapPreflightToHealth,
  parsePreflightOutput,
  runPythonModule,
} from "@/lib/server/medqa-backend";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const HEALTH_CACHE_TTL_MS = 45000;

let cachedHealth: { payload: ReturnType<typeof mapPreflightToHealth>; expiresAt: number } | null = null;

export async function GET() {
  const now = Date.now();
  if (cachedHealth && cachedHealth.expiresAt > now) {
    return NextResponse.json(cachedHealth.payload, {
      headers: {
        "Cache-Control": "no-store",
      },
    });
  }

  const preflight = await runPythonModule("execution.preflight", [], {
    timeoutMs: 45000,
  });

  const report = parsePreflightOutput(preflight.stdout);
  const payload = mapPreflightToHealth(report);

  cachedHealth = {
    payload,
    expiresAt: now + HEALTH_CACHE_TTL_MS,
  };

  if (preflight.timedOut) {
    return NextResponse.json(
      {
        ...payload,
        ok: false,
        ready: false,
      },
      {
        status: 504,
        headers: {
          "Cache-Control": "no-store",
        },
      }
    );
  }

  return NextResponse.json(payload, {
    headers: {
      "Cache-Control": "no-store",
    },
  });
}
