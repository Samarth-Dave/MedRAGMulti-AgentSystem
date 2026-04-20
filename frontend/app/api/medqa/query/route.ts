import { NextResponse } from "next/server";
import {
  mapOrchestratorToFrontendResult,
  parseOrchestratorOutput,
  runPythonModule,
} from "@/lib/server/medqa-backend";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

interface QueryPayload {
  query?: string;
  timeout?: number;
}

export async function POST(request: Request) {
  let payload: QueryPayload;
  try {
    payload = (await request.json()) as QueryPayload;
  } catch {
    return NextResponse.json(
      {
        ok: false,
        error: "Invalid JSON body.",
      },
      { status: 400 }
    );
  }

  const query = payload.query?.trim() || "";
  if (!query) {
    return NextResponse.json(
      {
        ok: false,
        error: "Query is required.",
      },
      { status: 400 }
    );
  }

  const timeoutSeconds = Math.max(Math.min(payload.timeout ?? 180, 600), 30);
  const runTimeoutMs = timeoutSeconds * 1000 + 45000;

  const run = await runPythonModule(
    "execution.orchestrator",
    ["--query", query, "--timeout", String(timeoutSeconds)],
    { timeoutMs: runTimeoutMs }
  );

  if (run.timedOut) {
    return NextResponse.json(
      {
        ok: false,
        error: "Backend timed out while processing this query.",
      },
      { status: 504 }
    );
  }

  const orchestratorResult = parseOrchestratorOutput(run.stdout);
  if (!orchestratorResult) {
    return NextResponse.json(
      {
        ok: false,
        error: "Could not parse backend response.",
        details: run.stderr || run.stdout || "No output returned by backend.",
      },
      { status: 502 }
    );
  }

  const mappedResult = mapOrchestratorToFrontendResult(orchestratorResult, query);
  if (!mappedResult) {
    return NextResponse.json(
      {
        ok: false,
        error: "Backend returned a non-terminal status.",
        details: orchestratorResult.message || orchestratorResult.reason || "Unknown backend state.",
      },
      { status: 502 }
    );
  }

  return NextResponse.json({
    ok: true,
    result: mappedResult,
    backendExitCode: run.exitCode,
  });
}
