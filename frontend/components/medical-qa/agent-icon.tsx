"use client";

import { Microscope, Database, Shield, FlaskConical } from "lucide-react";
import type { AgentState } from "./types";

interface AgentIconProps {
  icon: AgentState["icon"];
  className?: string;
}

export function AgentIcon({ icon, className = "w-5 h-5" }: AgentIconProps) {
  const icons = {
    microscope: Microscope,
    database: Database,
    shield: Shield,
    flask: FlaskConical,
  };

  const Icon = icons[icon];
  return <Icon className={className} />;
}
