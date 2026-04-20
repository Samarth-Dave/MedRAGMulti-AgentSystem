"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type {
  AgentState,
  ApiHealth,
  HistoryItem,
  QueryResult,
} from "@/components/medical-qa/types";
import { initialAgents } from "@/components/medical-qa/types";
import { fetchBackendHealth, submitMedicalQuery } from "@/lib/medical-qa-api";
import { getCachedResult, setCachedResult } from "@/lib/query-cache";

const HISTORY_STORAGE_KEY = "medqa-query-history";

const agentLogs: Record<number, string[]> = {
  1: [
    "Initializing biomedical NER...",
    "Extracting entities from query...",
    "Resolving concepts with UMLS...",
    "Classifying intent and ambiguity...",
  ],
  2: [
    "Searching PubMed evidence...",
    "Checking ClinicalTrials.gov...",
    "Scanning local guidelines database...",
    "Ranking sources by credibility...",
  ],
  3: [
    "Cross-checking MedlinePlus signal...",
    "Comparing with Neo4j knowledge graph...",
    "Assigning deterministic evidence grades...",
    "Filtering contradictory evidence...",
  ],
  4: [
    "Building validated findings list...",
    "Running synthesis safety gates...",
    "Formatting answer from accepted evidence...",
    "Assembling citations and disclaimer...",
  ],
};

const agentIndexByBackendId: Record<string, number> = {
  agent1_query_analyzer: 0,
  agent2_retrieval_specialist: 1,
  agent3_validation_specialist: 2,
  agent4_synthesis_agent: 3,
};

function fallbackResult(query: string, error: string): QueryResult {
  return {
    status: "rejected",
    confidenceScore: 0,
    evidenceGrade: "C",
    sourcesFound: {
      pubmed: 0,
      clinicalTrials: 0,
      guidelines: 0,
    },
    answer: "",
    citations: [],
    rejectionReason: `Backend request failed for "${query}": ${error}`,
  };
}

function buildAgentMetadata(
  result: QueryResult,
  agentIndex: number,
  terminalIndex: number
): Record<string, string | number> {
  if (agentIndex === 0) {
    if (terminalIndex > 0) {
      return {
        Outcome: "PASSED",
      };
    }
    return {
      Outcome: result.status.toUpperCase(),
    };
  }
  if (agentIndex === 1) {
    return {
      PubMed: result.sourcesFound.pubmed,
      CT: result.sourcesFound.clinicalTrials,
      Guidelines: result.sourcesFound.guidelines,
    };
  }
  if (agentIndex === 2) {
    return {
      Grade: result.evidenceGrade,
    };
  }
  return {
    Confidence: `${result.confidenceScore}%`,
  };
}

function serializeHistory(history: HistoryItem[]): string {
  return JSON.stringify(
    history.map((item) => ({
      ...item,
      timestamp: item.timestamp.toISOString(),
    }))
  );
}

function deserializeHistory(value: string | null): HistoryItem[] {
  if (!value) {
    return [];
  }

  try {
    const raw = JSON.parse(value) as Array<Omit<HistoryItem, "timestamp"> & { timestamp: string }>;
    return raw.map((item) => ({
      ...item,
      timestamp: new Date(item.timestamp),
    }));
  } catch {
    return [];
  }
}

export function useMedicalQASimulation() {
  const [agents, setAgents] = useState<AgentState[]>(initialAgents);
  const [progress, setProgress] = useState(0);
  const [isProcessing, setIsProcessing] = useState(false);
  const [showPipeline, setShowPipeline] = useState(false);
  const [showAnswer, setShowAnswer] = useState(false);
  const [result, setResult] = useState<QueryResult | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [historyHydrated, setHistoryHydrated] = useState(false);
  const [currentQuery, setCurrentQuery] = useState("");
  const [isApiConnected, setIsApiConnected] = useState(false);
  const [apiHealth, setApiHealth] = useState<ApiHealth | null>(null);
  const [lastHealthCheckAt, setLastHealthCheckAt] = useState<Date | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    setHistory(deserializeHistory(window.localStorage.getItem(HISTORY_STORAGE_KEY)));
    setHistoryHydrated(true);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined" || !historyHydrated) {
      return;
    }
    window.localStorage.setItem(HISTORY_STORAGE_KEY, serializeHistory(history));
  }, [history, historyHydrated]);

  const checkApiHealth = useCallback(async () => {
    try {
      const health = await fetchBackendHealth();
      setApiHealth(health);
      setIsApiConnected(health.ready);
      setLastHealthCheckAt(new Date());
      return health;
    } catch {
      setApiHealth(null);
      setIsApiConnected(false);
      setLastHealthCheckAt(new Date());
      return null;
    }
  }, []);

  useEffect(() => {
    checkApiHealth();
    const interval = window.setInterval(() => {
      void checkApiHealth();
    }, 30000);

    return () => window.clearInterval(interval);
  }, [checkApiHealth]);

  const processAgent = useCallback((agentIndex: number): Promise<void> => {
    return new Promise((resolve) => {
      const logs = agentLogs[agentIndex + 1] || [];
      let logIndex = 0;

      setAgents((prev) =>
        prev.map((agent, index) =>
          index === agentIndex ? { ...agent, status: "processing", logs: [] } : agent
        )
      );

      const logInterval = window.setInterval(() => {
        if (logIndex < logs.length) {
          setAgents((prev) =>
            prev.map((agent, index) =>
              index === agentIndex
                ? { ...agent, logs: [...agent.logs, logs[logIndex]] }
                : agent
            )
          );
          logIndex += 1;
          return;
        }

        window.clearInterval(logInterval);
        setAgents((prev) =>
          prev.map((agent, index) =>
            index === agentIndex ? { ...agent, status: "done" } : agent
          )
        );
        setProgress((agentIndex + 1) * 25);
        resolve();
      }, 160);
    });
  }, []);

  const finalizePipeline = useCallback((queryResult: QueryResult) => {
    const terminalIndex =
      typeof queryResult.terminalAgent === "string"
        ? agentIndexByBackendId[queryResult.terminalAgent] ?? 3
        : queryResult.status === "answered"
          ? 3
          : 0;

    setAgents((prev) =>
      prev.map((agent, index) => {
        if (index < terminalIndex) {
          return {
            ...agent,
            status: "done",
            metadata: buildAgentMetadata(queryResult, index, terminalIndex),
          };
        }

        if (index === terminalIndex) {
          return {
            ...agent,
            status:
              queryResult.status === "answered"
                ? "done"
                : queryResult.status === "escalated"
                  ? "escalated"
                  : "rejected",
            metadata: buildAgentMetadata(queryResult, index, terminalIndex),
          };
        }

        return {
          ...agent,
          status: "waiting",
          metadata: undefined,
        };
      })
    );

    const completedSteps = queryResult.status === "answered" ? 4 : terminalIndex + 1;
    setProgress(completedSteps * 25);
  }, []);

  const submitQuery = useCallback(
    async (query: string) => {
      setCurrentQuery(query);
      setIsProcessing(true);
      setShowPipeline(true);
      setShowAnswer(false);
      setResult(null);
      setProgress(0);
      setAgents(initialAgents);

      abortControllerRef.current?.abort();
      const abortController = new AbortController();
      abortControllerRef.current = abortController;

      setTimeout(() => {
        const pipelineSection = document.querySelector('[aria-label="Agent Pipeline Status"]');
        pipelineSection?.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 100);

      // ── Cache check ────────────────────────────────────────────────────────
      const cached = await getCachedResult(query);
      if (cached) {
        // Instant replay: fast-forward pipeline animation then show cached result
        for (let index = 0; index < 4; index += 1) {
          if (abortController.signal.aborted) return;
          await processAgent(index);
        }
        if (abortController.signal.aborted) return;
        cached.isCached = true;
        setResult(cached);
        finalizePipeline(cached);
        setShowAnswer(true);
        setIsProcessing(false);
        setIsApiConnected(true);

        setTimeout(() => {
          const answerSection =
            document
              .querySelector('[aria-label="Agent Pipeline Status"]')
              ?.parentElement?.nextElementSibling;
          answerSection?.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 100);

        const historyItem: HistoryItem = {
          id: Date.now().toString(),
          query,
          timestamp: new Date(),
          status: cached.status,
          result: cached,
        };
        setHistory((prev) => [historyItem, ...prev]);
        return;
      }

      // ── Live backend call ──────────────────────────────────────────────────
      const backendPromise = submitMedicalQuery(query, { signal: abortController.signal }).catch((error: Error) => {
        if (error.name === "AbortError") {
          return null; // Silent failure on abort
        }
        setIsApiConnected(false);
        return fallbackResult(query, error.message);
      });

      for (let index = 0; index < 4; index += 1) {
        if (abortController.signal.aborted) return;
        await processAgent(index);
        await new Promise((resolve) => window.setTimeout(resolve, 220));
      }

      const queryResult = await backendPromise;
      if (abortController.signal.aborted || !queryResult) return;
      setResult(queryResult);
      finalizePipeline(queryResult);
      setShowAnswer(true);
      setIsProcessing(false);

      if (queryResult.rejectionReason?.startsWith("Backend request failed")) {
        await checkApiHealth();
      } else {
        setIsApiConnected(true);
        // Persist to IndexedDB cache (only answered queries)
        void setCachedResult(query, queryResult);
      }

      setTimeout(() => {
        const answerSection =
          document
            .querySelector('[aria-label="Agent Pipeline Status"]')
            ?.parentElement?.nextElementSibling;
        answerSection?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 100);

      const historyItem: HistoryItem = {
        id: Date.now().toString(),
        query,
        timestamp: new Date(),
        status: queryResult.status,
        result: queryResult,
      };
      setHistory((prev) => [historyItem, ...prev]);
    },
    [checkApiHealth, finalizePipeline, processAgent]
  );

  const reset = useCallback(() => {
    abortControllerRef.current?.abort();
    setAgents(initialAgents);
    setProgress(0);
    setIsProcessing(false);
    setShowPipeline(false);
    setShowAnswer(false);
    setResult(null);
    setCurrentQuery("");
  }, []);

  const cancelQuery = useCallback(() => {
    abortControllerRef.current?.abort();
    setIsProcessing(false);
    setShowPipeline(false);
    setAgents(initialAgents);
    setProgress(0);
  }, []);

  const loadHistoryItem = useCallback(
    (item: HistoryItem) => {
      if (!item.result) {
        return;
      }

      setCurrentQuery(item.query);
      setShowPipeline(true);
      setShowAnswer(true);
      setResult(item.result);
      setIsProcessing(false);
      finalizePipeline(item.result);
    },
    [finalizePipeline]
  );

  const deleteHistoryItem = useCallback((id: string) => {
    setHistory((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clearHistory = useCallback(() => {
    setHistory([]);
  }, []);

  return {
    agents,
    progress,
    isProcessing,
    showPipeline,
    showAnswer,
    result,
    history,
    currentQuery,
    isApiConnected,
    apiHealth,
    lastHealthCheckAt,
    submitQuery,
    cancelQuery,
    reset,
    loadHistoryItem,
    deleteHistoryItem,
    clearHistory,
    checkApiHealth,
  };
}
