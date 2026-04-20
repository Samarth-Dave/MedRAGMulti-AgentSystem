export type AgentStatus = "waiting" | "processing" | "done" | "escalated" | "rejected";

export type QueryStatus = "answered" | "escalated" | "rejected";

export type EvidenceGrade = "A" | "B" | "C" | "D";

export interface AgentState {
  id: number;
  name: string;
  subtitle: string;
  icon: "microscope" | "database" | "shield" | "flask";
  status: AgentStatus;
  logs: string[];
  metadata?: Record<string, string | number>;
}

export interface Citation {
  id: number;
  authors: string;
  title: string;
  journal?: string;
  sourceId?: string;
  year?: number;
  impactFactor?: number;
  grade: EvidenceGrade;
  url?: string;
}

export interface QueryResult {
  status: QueryStatus;
  confidenceScore: number;
  evidenceGrade: EvidenceGrade;
  sourcesFound: {
    pubmed: number;
    clinicalTrials: number;
    guidelines: number;
  };
  answer: string;
  citations: Citation[];
  disclaimer?: string;
  terminalAgent?: string;
  escalationReason?: string;
  rejectionReason?: string;
  isCached?: boolean;
}

export interface HistoryItem {
  id: string;
  query: string;
  timestamp: Date;
  status: QueryStatus;
  result?: QueryResult;
}

export interface ApiCheck {
  ok: boolean;
  [key: string]: unknown;
}

export interface ApiHealth {
  ok: boolean;
  ready: boolean;
  service: string;
  timestamp: string;
  checks: {
    environment: ApiCheck;
    guidelines_db: ApiCheck;
    spacy_model: ApiCheck;
    neo4j: ApiCheck;
  };
}

export const initialAgents: AgentState[] = [
  {
    id: 1,
    name: "Query Analyzer",
    subtitle: "NER & Intent Detection",
    icon: "microscope",
    status: "waiting",
    logs: [],
  },
  {
    id: 2,
    name: "Retrieval Specialist",
    subtitle: "Evidence Gathering",
    icon: "database",
    status: "waiting",
    logs: [],
  },
  {
    id: 3,
    name: "Validation Specialist",
    subtitle: "Credibility Assessment",
    icon: "shield",
    status: "waiting",
    logs: [],
  },
  {
    id: 4,
    name: "Synthesis Agent",
    subtitle: "Answer Generation",
    icon: "flask",
    status: "waiting",
    logs: [],
  },
];
