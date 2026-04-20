"use client";

import { cn } from "@/lib/utils";

interface PipelineConnectorProps {
  isActive: boolean;
}

export function PipelineConnector({ isActive }: PipelineConnectorProps) {
  return (
    <div className="hidden md:flex items-center justify-center w-8 flex-shrink-0">
      <svg width="32" height="24" viewBox="0 0 32 24" className="overflow-visible">
        <line
          x1="0"
          y1="12"
          x2="32"
          y2="12"
          stroke="currentColor"
          strokeWidth="2"
          strokeDasharray="4 4"
          className={cn(
            "transition-colors duration-300",
            isActive ? "text-sage animate-dash-flow" : "text-mist"
          )}
        />
        <polygon
          points="28,8 32,12 28,16"
          fill="currentColor"
          className={cn(
            "transition-colors duration-300",
            isActive ? "text-sage" : "text-mist"
          )}
        />
      </svg>
    </div>
  );
}
