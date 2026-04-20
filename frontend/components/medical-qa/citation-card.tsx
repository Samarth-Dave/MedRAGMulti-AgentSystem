"use client";

import { motion } from "framer-motion";
import { ExternalLink } from "lucide-react";
import type { Citation } from "./types";

interface CitationCardProps {
  citation: Citation;
  index: number;
}

const gradeColors = {
  A: "bg-confidence-hi/10 text-confidence-hi border-confidence-hi/30",
  B: "bg-confidence-md/10 text-confidence-md border-confidence-md/30",
  C: "bg-confidence-lo/10 text-confidence-lo border-confidence-lo/30",
  D: "bg-crimson-alert/10 text-crimson-alert border-crimson-alert/30",
};

export function CitationCard({ citation, index }: CitationCardProps) {
  const impactWidth = citation.impactFactor
    ? Math.min((citation.impactFactor / 100) * 100, 100)
    : 0;
  const subtitle = [citation.journal, citation.year].filter(Boolean).join(" ");

  return (
    <motion.div
      className="bg-white border border-mist rounded-lg p-4 hover:shadow-md transition-shadow"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay: index * 0.08 }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="mb-1 flex items-center gap-2">
            <span className="text-sm font-mono font-medium text-forest">[{citation.id}]</span>
            <span className="truncate text-sm text-slate">{citation.authors}</span>
            {subtitle && <span className="text-sm text-muted-foreground">- {subtitle}</span>}
          </div>
          <p className="line-clamp-2 text-sm text-slate/80">{citation.title}</p>
        </div>

        {citation.impactFactor && (
          <span className="flex-shrink-0 rounded bg-info-blue/10 px-2 py-0.5 text-xs font-mono text-info-blue">
            IF: {citation.impactFactor}
          </span>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between border-t border-mist pt-3">
        <div className="flex items-center gap-3">
          {citation.impactFactor && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Impact</span>
              <div className="h-1.5 w-20 overflow-hidden rounded-full bg-mist">
                <div
                  className="h-full rounded-full bg-info-blue"
                  style={{ width: `${impactWidth}%` }}
                />
              </div>
            </div>
          )}
          <span
            className={`rounded border px-2 py-0.5 text-xs font-medium ${gradeColors[citation.grade]}`}
          >
            Grade {citation.grade}
          </span>
        </div>

        {citation.url ? (
          <a
            href={citation.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1 text-xs text-info-blue hover:underline"
          >
            Open
            <ExternalLink className="h-3 w-3" />
          </a>
        ) : (
          <span className="text-xs text-muted-foreground">{citation.sourceId || "Reference only"}</span>
        )}
      </div>
    </motion.div>
  );
}
