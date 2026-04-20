"use client";

import { motion } from "framer-motion";
import { Check, AlertTriangle, X, Loader2, Clock } from "lucide-react";
import type { AgentStatus } from "./types";

interface StatusBadgeProps {
  status: AgentStatus;
}

const statusConfig = {
  waiting: {
    label: "WAITING",
    icon: Clock,
    className: "badge-waiting",
  },
  processing: {
    label: "PROCESSING",
    icon: Loader2,
    className: "badge-processing",
  },
  done: {
    label: "DONE",
    icon: Check,
    className: "badge-answered",
  },
  escalated: {
    label: "ESCALATED",
    icon: AlertTriangle,
    className: "badge-escalated",
  },
  rejected: {
    label: "REJECTED",
    icon: X,
    className: "badge-rejected",
  },
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const config = statusConfig[status];
  const Icon = config.icon;

  return (
    <motion.span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-full ${config.className}`}
      initial={{ scale: 0.9, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ duration: 0.2 }}
    >
      <Icon
        className={`w-3 h-3 ${status === "processing" ? "animate-spin" : ""}`}
      />
      {config.label}
    </motion.span>
  );
}
