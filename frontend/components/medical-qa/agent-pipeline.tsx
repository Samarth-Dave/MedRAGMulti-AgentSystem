"use client";

import { motion } from "framer-motion";
import { AgentCard } from "./agent-card";
import { PipelineConnector } from "./pipeline-connector";
import { ProgressBar } from "./progress-bar";
import type { AgentState } from "./types";

interface AgentPipelineProps {
  agents: AgentState[];
  progress: number;
  isVisible: boolean;
}

export function AgentPipeline({ agents, progress, isVisible }: AgentPipelineProps) {
  if (!isVisible) return null;

  const activeAgentIndex = agents.findIndex(
    (a) => a.status === "processing"
  );

  return (
    <motion.section
      className="w-full max-w-6xl mx-auto px-4 py-8"
      initial={{ opacity: 0, y: 40 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: [0.34, 1.56, 0.64, 1] }}
      aria-label="Agent Pipeline Status"
      aria-live="polite"
    >
      <div className="bg-white/80 backdrop-blur-sm rounded-2xl border border-mist p-6 shadow-sm">
        {/* Pipeline Header */}
        <div className="flex items-center gap-3 mb-6">
          <div className="flex items-center gap-2">
            {agents.map((agent, i) => (
              <div key={agent.id} className="flex items-center">
                <div
                  className={`w-3 h-3 rounded-full transition-colors duration-300 ${
                    agent.status === "done"
                      ? "bg-confidence-hi"
                      : agent.status === "processing"
                      ? "bg-amber-caution animate-pulse"
                      : agent.status === "escalated"
                      ? "bg-amber-caution"
                      : agent.status === "rejected"
                      ? "bg-crimson-alert"
                      : "bg-mist"
                  }`}
                />
                {i < agents.length - 1 && (
                  <div className="w-6 h-0.5 bg-mist mx-1" />
                )}
              </div>
            ))}
          </div>
          <span className="text-sm text-muted-foreground ml-auto">
            {agents.filter((a) => a.status === "done").length} / {agents.length} agents complete
          </span>
        </div>

        {/* Agent Cards Grid */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 md:gap-2 items-start">
          {agents.map((agent, index) => (
            <div key={agent.id} className="flex items-start">
              <div className="flex-1">
                <AgentCard
                  agent={agent}
                  isActive={
                    agent.status === "processing" ||
                    (activeAgentIndex === -1 && index === 0 && progress === 0)
                  }
                />
              </div>
              {index < agents.length - 1 && (
                <PipelineConnector
                  isActive={
                    agents[index].status === "done" ||
                    agents[index + 1].status === "processing"
                  }
                />
              )}
            </div>
          ))}
        </div>

        {/* Progress Bar */}
        <ProgressBar progress={progress} />
      </div>
    </motion.section>
  );
}
