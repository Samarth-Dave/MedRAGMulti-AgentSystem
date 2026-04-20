"use client";

import type { ApiHealth, Citation, QueryResult } from "@/components/medical-qa/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_MEDQA_API_URL?.replace(/\/$/, "") || "/api/medqa";

interface BackendCitation {
  title: string;
  authors?: string[];
  year?: number;
  pmid?: string;
  doi?: string;
  nct_id?: string;
  grade: "A" | "B" | "C" | "D";
}

interface BackendResult {
  status: "answered" | "escalated" | "rejected" | "error" | "unknown";
  query: string;
  answer?: string;
  confidence_score?: number;
  evidence_grade?: "A" | "B" | "C" | "D";
  evidence_grades?: string[];
  sources_found?: {
    pubmed?: number;
    clinicaltrials?: number;
    guideline?: number;
  };
  citations?: BackendCitation[];
  disclaimer?: string;
  reason?: string;
  clarification_needed?: string | null;
  terminal_agent?: string;
  message?: string;
}

interface QueryApiResponse {
  ok: boolean;
  result?: BackendResult;
  error?: string;
  details?: string;
}

function buildCitationUrl(citation: BackendCitation): string | undefined {
  if (citation.pmid) {
    return `https://pubmed.ncbi.nlm.nih.gov/${citation.pmid}/`;
  }
  if (citation.doi) {
    return `https://doi.org/${citation.doi}`;
  }
  if (citation.nct_id) {
    return `https://clinicaltrials.gov/study/${citation.nct_id}`;
  }
  return undefined;
}

function buildCitationSourceId(citation: BackendCitation): string | undefined {
  if (citation.pmid) {
    return `PMID ${citation.pmid}`;
  }
  if (citation.doi) {
    return `DOI ${citation.doi}`;
  }
  if (citation.nct_id) {
    return `NCT ${citation.nct_id}`;
  }
  return undefined;
}

function mapCitation(citation: BackendCitation, index: number): Citation {
  return {
    id: index + 1,
    authors: citation.authors?.join(", ") || "Unknown authors",
    title: citation.title,
    journal: buildCitationSourceId(citation),
    sourceId: buildCitationSourceId(citation),
    year: citation.year,
    grade: citation.grade,
    url: buildCitationUrl(citation),
  };
}

function normalizeResult(result: BackendResult): QueryResult {
  const fallbackSources = result.sources_found || {};
  const normalizedStatus =
    result.status === "answered" || result.status === "escalated" || result.status === "rejected"
      ? result.status
      : "rejected";

  return {
    status: normalizedStatus,
    confidenceScore: Math.round((result.confidence_score || 0) * 100),
    evidenceGrade: result.evidence_grade || "C",
    sourcesFound: {
      pubmed: fallbackSources.pubmed || 0,
      clinicalTrials: fallbackSources.clinicaltrials || 0,
      guidelines: fallbackSources.guideline || 0,
    },
    answer: result.answer || "",
    citations: (result.citations || []).map(mapCitation),
    disclaimer: result.disclaimer,
    terminalAgent: result.terminal_agent,
    escalationReason:
      result.reason || result.clarification_needed || "Human review is recommended for this query.",
    rejectionReason:
      result.reason || result.message || "The backend could not return a safe medical answer.",
  };
}

export async function fetchBackendHealth(signal?: AbortSignal): Promise<ApiHealth> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}.`);
  }

  return (await response.json()) as ApiHealth;
}

export async function submitMedicalQuery(
  query: string,
  options?: { timeout?: number; signal?: AbortSignal }
): Promise<QueryResult> {
  const response = await fetch(`${API_BASE_URL}/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      query,
      timeout: options?.timeout ?? 120,
    }),
    signal: options?.signal,
  });

  const payload = (await response.json()) as QueryApiResponse;
  if (!response.ok || !payload.ok || !payload.result) {
    throw new Error(payload.details || payload.error || `Query failed with status ${response.status}.`);
  }

  return normalizeResult(payload.result);
}

export { API_BASE_URL };
