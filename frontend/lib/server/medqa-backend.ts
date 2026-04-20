import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";

interface PythonRunResult {
  stdout: string;
  stderr: string;
  exitCode: number | null;
  timedOut: boolean;
}

interface PreflightReport {
  ok?: boolean;
  env?: {
    required?: Record<string, boolean>;
  };
  spacy_models?: Record<string, boolean>;
  filesystem?: {
    guidelines_db_exists?: boolean;
  };
}

interface OrchestratorCitation {
  title?: string;
  authors?: string[];
  year?: number;
  pmid?: string;
  doi?: string;
  nct_id?: string;
  grade?: "A" | "B" | "C" | "D";
}

interface OrchestratorOutput {
  status?: "answered" | "escalated" | "rejected" | "error" | "unknown";
  query?: string;
  answer?: string;
  confidence_score?: number;
  evidence_grades?: string[];
  citations?: OrchestratorCitation[];
  disclaimer?: string;
  reason?: string;
  clarification_needed?: string | null;
  message?: string;
}

export interface FrontendBackendResult {
  status: "answered" | "escalated" | "rejected";
  query: string;
  answer?: string;
  confidence_score?: number;
  evidence_grade?: "A" | "B" | "C" | "D";
  evidence_grades?: string[];
  sources_found?: {
    pubmed: number;
    clinicaltrials: number;
    guideline: number;
  };
  citations?: Array<{
    title: string;
    authors?: string[];
    year?: number;
    pmid?: string;
    doi?: string;
    nct_id?: string;
    grade: "A" | "B" | "C" | "D";
  }>;
  disclaimer?: string;
  reason?: string;
  clarification_needed?: string | null;
  terminal_agent?: string;
  message?: string;
}

export interface FrontendHealthResult {
  ok: boolean;
  ready: boolean;
  service: string;
  timestamp: string;
  checks: {
    environment: {
      ok: boolean;
      missing: string[];
    };
    guidelines_db: {
      ok: boolean;
      path: string;
    };
    spacy_model: {
      ok: boolean;
      model: string | null;
    };
    neo4j: {
      ok: boolean;
      database: string;
    };
  };
}

function resolveBackendRoot(): string {
  const cwd = /* turbopackIgnore: true */ process.cwd();
  const candidates = [
    cwd,
    path.resolve(cwd, ".."),
    path.resolve(cwd, "../.."),
  ];

  for (const candidate of candidates) {
    if (existsSync(path.join(candidate, "execution", "orchestrator.py"))) {
      return candidate;
    }
  }

  return path.resolve(cwd, "..");
}

function getPythonCommand(): string {
  return process.env.MEDQA_PYTHON_BIN?.trim() || "python";
}

function pickPrimaryGrade(grades: string[] | undefined): "A" | "B" | "C" | "D" {
  if (!grades || grades.length === 0) {
    return "C";
  }
  const normalized = grades.find((grade) => grade === "A" || grade === "B" || grade === "C" || grade === "D");
  return (normalized as "A" | "B" | "C" | "D" | undefined) || "C";
}

function parseJsonFromOutput<T>(text: string): T | null {
  const trimmed = text.trim();
  if (!trimmed) {
    return null;
  }

  try {
    return JSON.parse(trimmed) as T;
  } catch {
    // Fallback: parse from the first plausible JSON object onward.
  }

  for (let index = trimmed.indexOf("{"); index >= 0; index = trimmed.indexOf("{", index + 1)) {
    const candidate = trimmed.slice(index);
    try {
      return JSON.parse(candidate) as T;
    } catch {
      // Continue scanning for the next JSON object boundary.
    }
  }

  return null;
}

export async function runPythonModule(
  moduleName: string,
  args: string[],
  options?: {
    timeoutMs?: number;
  }
): Promise<PythonRunResult> {
  const backendRoot = resolveBackendRoot();
  const pythonCommand = getPythonCommand();
  const timeoutMs = Math.max(options?.timeoutMs ?? 120000, 1000);

  return await new Promise<PythonRunResult>((resolve) => {
    const child = spawn(pythonCommand, ["-m", moduleName, ...args], {
      cwd: backendRoot,
      env: {
        ...process.env,
        PYTHONUTF8: "1",
      },
      stdio: ["ignore", "pipe", "pipe"],
    });

    let stdout = "";
    let stderr = "";
    let finished = false;
    let timedOut = false;

    const done = (exitCode: number | null) => {
      if (finished) {
        return;
      }
      finished = true;
      clearTimeout(timeoutHandle);
      resolve({ stdout, stderr, exitCode, timedOut });
    };

    const timeoutHandle = setTimeout(() => {
      timedOut = true;
      child.kill();
    }, timeoutMs);

    child.stdout.on("data", (chunk: Buffer | string) => {
      stdout += chunk.toString();
    });

    child.stderr.on("data", (chunk: Buffer | string) => {
      stderr += chunk.toString();
    });

    child.on("error", (error) => {
      stderr += `\n${error.message}`;
      done(1);
    });

    child.on("close", (code) => {
      done(code);
    });
  });
}

function toBridgeCitations(citations: OrchestratorCitation[] = []): FrontendBackendResult["citations"] {
  return citations.map((citation) => ({
    title: citation.title || "Untitled source",
    authors: citation.authors || [],
    year: citation.year,
    pmid: citation.pmid,
    doi: citation.doi,
    nct_id: citation.nct_id,
    grade: citation.grade || "C",
  }));
}

function deriveSourceCounts(citations: FrontendBackendResult["citations"] | undefined) {
  const sourceList = citations || [];
  const pubmed = sourceList.filter((citation) => Boolean(citation.pmid || citation.doi)).length;
  const clinicalTrials = sourceList.filter((citation) => Boolean(citation.nct_id)).length;
  const guideline = Math.max(sourceList.length - pubmed - clinicalTrials, 0);

  return {
    pubmed,
    clinicaltrials: clinicalTrials,
    guideline,
  };
}

export function mapOrchestratorToFrontendResult(
  output: OrchestratorOutput,
  fallbackQuery: string
): FrontendBackendResult | null {
  const status = output.status;
  if (status !== "answered" && status !== "escalated" && status !== "rejected") {
    return null;
  }

  const query = output.query || fallbackQuery;
  const evidenceGrades = output.evidence_grades || [];
  const citations = toBridgeCitations(output.citations || []);

  if (status === "answered") {
    return {
      status,
      query,
      answer: output.answer || "",
      confidence_score: typeof output.confidence_score === "number" ? output.confidence_score : 0,
      evidence_grades: evidenceGrades,
      evidence_grade: pickPrimaryGrade(evidenceGrades),
      sources_found: deriveSourceCounts(citations),
      citations,
      disclaimer: output.disclaimer,
      terminal_agent: "agent4_synthesis_agent",
    };
  }

  if (status === "escalated") {
    return {
      status,
      query,
      reason: output.reason || "A clarification is needed before answering safely.",
      clarification_needed: output.clarification_needed || null,
      terminal_agent: "agent1_query_analyzer",
      message: output.message,
      confidence_score: 0,
      evidence_grade: "C",
      evidence_grades: [],
      sources_found: {
        pubmed: 0,
        clinicaltrials: 0,
        guideline: 0,
      },
      citations: [],
      answer: "",
    };
  }

  return {
    status,
    query,
    reason: output.reason || output.message || "The query could not be answered safely.",
    terminal_agent: "agent1_query_analyzer",
    message: output.message,
    confidence_score: 0,
    evidence_grade: "C",
    evidence_grades: [],
    sources_found: {
      pubmed: 0,
      clinicaltrials: 0,
      guideline: 0,
    },
    citations: [],
    answer: "",
  };
}

export function mapPreflightToHealth(report: PreflightReport | null): FrontendHealthResult {
  const required = report?.env?.required || {};
  const missing = Object.keys(required).filter((key) => !required[key]);
  const spacyModels = report?.spacy_models || {};
  const availableSpacyModel = Object.keys(spacyModels).find((model) => spacyModels[model]) || null;
  const neo4jConfigured = Boolean(required.NEO4J_URI && required.NEO4J_USER && required.NEO4J_PASSWORD);
  const guidelinesReady = Boolean(report?.filesystem?.guidelines_db_exists);

  return {
    ok: true,
    ready: Boolean(report?.ok),
    service: "MedRAG Frontend Bridge",
    timestamp: new Date().toISOString(),
    checks: {
      environment: {
        ok: missing.length === 0,
        missing,
      },
      guidelines_db: {
        ok: guidelinesReady,
        path: ".tmp/guidelines.db",
      },
      spacy_model: {
        ok: Boolean(availableSpacyModel),
        model: availableSpacyModel,
      },
      neo4j: {
        ok: neo4jConfigured,
        database: process.env.NEO4J_URI || "not configured",
      },
    },
  };
}

export function parsePreflightOutput(stdout: string): PreflightReport | null {
  return parseJsonFromOutput<PreflightReport>(stdout);
}

export function parseOrchestratorOutput(stdout: string): OrchestratorOutput | null {
  return parseJsonFromOutput<OrchestratorOutput>(stdout);
}
