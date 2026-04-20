"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { ChevronDown } from "lucide-react";
import { AgentIcon } from "./agent-icon";
import { StatusBadge } from "./status-badge";
import { AgentTerminal } from "./agent-terminal";
import type { AgentState } from "./types";
import { cn } from "@/lib/utils";

interface AgentCardProps {
  agent: AgentState;
  isActive: boolean;
}

export function AgentCard({ agent, isActive }: AgentCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const isProcessing = agent.status === "processing";
  const isDone = agent.status === "done";

  return (
    <motion.div
      className={cn(
        "relative bg-white rounded-xl border p-4 transition-all duration-300",
        isActive && "border-l-[3px] border-l-sage shadow-md",
        isProcessing && "bg-foam animate-pulse-glow",
        !isActive && "border-mist"
      )}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ translateY: -2 }}
      transition={{ duration: 0.15 }}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          {/* Icon with status indicator */}
          <div
            className={cn(
              "flex items-center justify-center w-10 h-10 rounded-lg transition-colors",
              isActive ? "bg-sage/20 text-forest" : "bg-muted text-muted-foreground"
            )}
          >
            <AgentIcon icon={agent.icon} />
          </div>

          <div>
            <h3 className="font-serif text-base text-forest font-medium">
              {agent.name}
            </h3>
            <p className="text-xs text-muted-foreground">{agent.subtitle}</p>
          </div>
        </div>

        <StatusBadge status={agent.status} />
      </div>

      {/* Done checkmark animation */}
      {isDone && (
        <div className="absolute top-3 right-3">
          <svg className="w-5 h-5 text-confidence-hi" viewBox="0 0 24 24">
            <motion.path
              d="M5 13l4 4L19 7"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="animate-draw-check"
            />
          </svg>
        </div>
      )}

      {/* Metadata chips */}
      {agent.metadata && Object.keys(agent.metadata).length > 0 && (
        <div className="flex flex-wrap gap-2 mt-3">
          {Object.entries(agent.metadata).map(([key, value]) => (
            <span
              key={key}
              className="inline-flex items-center px-2 py-0.5 text-xs font-mono bg-mist/50 text-slate rounded"
            >
              {key}: {value}
            </span>
          ))}
        </div>
      )}

      {/* Expand toggle */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="flex items-center gap-1 mt-3 text-xs text-muted-foreground hover:text-forest transition-colors"
        aria-expanded={isExpanded}
        aria-label={isExpanded ? "Hide logs" : "Show logs"}
      >
        <ChevronDown
          className={cn(
            "w-3 h-3 transition-transform",
            isExpanded && "rotate-180"
          )}
        />
        {isExpanded ? "Hide" : "Show"} logs
      </button>

      {/* Terminal logs */}
      <AgentTerminal logs={agent.logs} isExpanded={isExpanded} />
    </motion.div>
  );
}
