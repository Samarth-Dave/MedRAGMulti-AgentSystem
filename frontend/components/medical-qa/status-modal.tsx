"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, FileText, CheckCircle, Server, Database, Cpu, Wifi, AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ApiHealth } from "./types";

interface StatusModalProps {
  isOpen: boolean;
  onClose: () => void;
  isApiConnected: boolean;
  health: ApiHealth | null;
  lastCheckedAt?: Date | null;
}

export function StatusModal({
  isOpen,
  onClose,
  isApiConnected,
  health,
  lastCheckedAt,
}: StatusModalProps) {
  const services = [
    {
      name: "Backend API",
      ok: isApiConnected,
      detail: health?.service || "Waiting for backend health check",
      icon: Server,
    },
    {
      name: "Query Analyzer Models",
      ok: Boolean(health?.checks.spacy_model?.ok),
      detail: String(health?.checks.spacy_model?.model || "spaCy model unavailable"),
      icon: Cpu,
    },
    {
      name: "Neo4j Graph",
      ok: Boolean(health?.checks.neo4j?.ok),
      detail: String(health?.checks.neo4j?.database || "No database configured"),
      icon: Database,
    },
    {
      name: "Guidelines Database",
      ok: Boolean(health?.checks.guidelines_db?.ok),
      detail: health?.checks.guidelines_db?.ok ? "Local SQLite database ready" : "Run setup_guidelines_db.py",
      icon: CheckCircle,
    },
    {
      name: "Environment",
      ok: Boolean(health?.checks.environment?.ok),
      detail: health?.checks.environment?.ok
        ? "Required backend credentials present"
        : `Missing: ${String((health?.checks.environment?.missing as string[] | undefined)?.join(", ") || "unknown")}`,
      icon: Wifi,
    },
  ];

  const allOperational = services.every((service) => service.ok);

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          <motion.div
            className="fixed inset-0 bg-slate/40 backdrop-blur-sm z-50"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.div
            className="fixed inset-x-4 top-20 max-w-md mx-auto bg-white rounded-2xl shadow-xl z-50 overflow-hidden"
            initial={{ opacity: 0, y: -20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -20, scale: 0.95 }}
            transition={{ duration: 0.2 }}
          >
            <div className="flex items-center justify-between p-4 border-b border-mist">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-forest" />
                <h2 className="font-serif text-xl text-forest">System Status</h2>
              </div>
              <Button variant="ghost" size="icon" onClick={onClose}>
                <X className="w-4 h-4" />
              </Button>
            </div>

            <div className="p-6">
              {/* Overall Status */}
              <div className={`flex items-center gap-3 p-4 rounded-xl mb-6 ${
                allOperational ? "bg-confidence-hi/10 border border-confidence-hi/30" : "bg-amber-caution/10 border border-amber-caution/30"
              }`}>
                <motion.div
                  className={`w-4 h-4 rounded-full ${allOperational ? "bg-confidence-hi" : "bg-amber-caution"}`}
                  animate={{ scale: [1, 1.2, 1] }}
                  transition={{ duration: 2, repeat: Infinity }}
                />
                <div>
                  <span className={`font-medium ${allOperational ? "text-confidence-hi" : "text-amber-caution"}`}>
                    {allOperational ? "All Systems Operational" : "Partial Outage"}
                  </span>
                  <p className="text-xs text-muted-foreground">
                    Last checked: {(lastCheckedAt || new Date()).toLocaleTimeString()}
                  </p>
                </div>
              </div>

              {/* Service Status */}
              <h3 className="text-sm font-medium text-slate mb-3">Services</h3>
              <div className="space-y-2">
                {services.map((service, i) => {
                  const Icon = service.icon;
                  return (
                    <motion.div
                      key={service.name}
                      className="flex items-center justify-between p-3 rounded-lg border border-mist hover:bg-foam transition-colors"
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.05 }}
                    >
                      <div className="flex items-center gap-3">
                        <Icon className="w-4 h-4 text-muted-foreground" />
                        <div>
                          <span className="text-sm text-slate">{service.name}</span>
                          <p className="text-xs text-muted-foreground">{service.detail}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 ml-4">
                        <div className={`w-2 h-2 rounded-full ${
                          service.ok ? "bg-confidence-hi" : "bg-crimson-alert"
                        }`} />
                      </div>
                    </motion.div>
                  );
                })}
              </div>

              {!allOperational && (
                <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0 text-amber-600" />
                  <p className="text-xs leading-relaxed text-amber-800">
                    The frontend is connected to a real backend now. If one of these checks is failing,
                    the UI may still load but live medical queries can reject or error until the missing
                    backend dependency is fixed.
                  </p>
                </div>
              )}

              {/* API Connection */}
              <div className="mt-6 pt-4 border-t border-mist">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">API Connection</span>
                  <div className="flex items-center gap-2">
                    <motion.div
                      className={`w-2 h-2 rounded-full ${isApiConnected ? "bg-confidence-hi" : "bg-crimson-alert"}`}
                      animate={isApiConnected ? { scale: [1, 1.3, 1], opacity: [1, 0.7, 1] } : {}}
                      transition={{ duration: 2, repeat: Infinity }}
                    />
                    <span className={`text-sm font-medium ${isApiConnected ? "text-confidence-hi" : "text-crimson-alert"}`}>
                      {isApiConnected ? "Connected" : "Disconnected"}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
