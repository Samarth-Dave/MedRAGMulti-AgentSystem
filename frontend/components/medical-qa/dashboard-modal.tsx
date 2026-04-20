"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, Activity, TrendingUp, Clock, CheckCircle, AlertTriangle, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { HistoryItem } from "./types";

interface DashboardModalProps {
  isOpen: boolean;
  onClose: () => void;
  history: HistoryItem[];
}

export function DashboardModal({ isOpen, onClose, history }: DashboardModalProps) {
  const stats = {
    total: history.length,
    answered: history.filter((h) => h.status === "answered").length,
    escalated: history.filter((h) => h.status === "escalated").length,
    rejected: history.filter((h) => h.status === "rejected").length,
    avgConfidence: history.length > 0 
      ? Math.round(
          history
            .filter((h) => h.result?.confidenceScore)
            .reduce((acc, h) => acc + (h.result?.confidenceScore || 0), 0) /
          Math.max(history.filter((h) => h.result?.confidenceScore).length, 1)
        )
      : 0,
  };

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
            className="fixed inset-x-4 top-20 max-w-2xl mx-auto bg-white rounded-2xl shadow-xl z-50 overflow-hidden"
            initial={{ opacity: 0, y: -20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -20, scale: 0.95 }}
            transition={{ duration: 0.2 }}
          >
            <div className="flex items-center justify-between p-4 border-b border-mist">
              <div className="flex items-center gap-2">
                <Activity className="w-5 h-5 text-forest" />
                <h2 className="font-serif text-xl text-forest">Dashboard</h2>
              </div>
              <Button variant="ghost" size="icon" onClick={onClose}>
                <X className="w-4 h-4" />
              </Button>
            </div>

            <div className="p-6">
              {/* Stats Grid */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                <div className="bg-foam rounded-xl p-4 text-center">
                  <div className="text-3xl font-serif text-forest">{stats.total}</div>
                  <div className="text-xs text-muted-foreground mt-1">Total Queries</div>
                </div>
                <div className="bg-confidence-hi/10 rounded-xl p-4 text-center">
                  <div className="flex items-center justify-center gap-1">
                    <CheckCircle className="w-5 h-5 text-confidence-hi" />
                    <span className="text-3xl font-serif text-confidence-hi">{stats.answered}</span>
                  </div>
                  <div className="text-xs text-muted-foreground mt-1">Answered</div>
                </div>
                <div className="bg-amber-caution/10 rounded-xl p-4 text-center">
                  <div className="flex items-center justify-center gap-1">
                    <AlertTriangle className="w-5 h-5 text-amber-caution" />
                    <span className="text-3xl font-serif text-amber-caution">{stats.escalated}</span>
                  </div>
                  <div className="text-xs text-muted-foreground mt-1">Escalated</div>
                </div>
                <div className="bg-crimson-alert/10 rounded-xl p-4 text-center">
                  <div className="flex items-center justify-center gap-1">
                    <XCircle className="w-5 h-5 text-crimson-alert" />
                    <span className="text-3xl font-serif text-crimson-alert">{stats.rejected}</span>
                  </div>
                  <div className="text-xs text-muted-foreground mt-1">Rejected</div>
                </div>
              </div>

              {/* Confidence Chart */}
              <div className="bg-foam/50 rounded-xl p-4">
                <div className="flex items-center gap-2 mb-3">
                  <TrendingUp className="w-4 h-4 text-forest" />
                  <h3 className="text-sm font-medium text-forest">Average Confidence</h3>
                </div>
                <div className="flex items-end gap-2">
                  <span className="text-4xl font-serif text-forest">{stats.avgConfidence}%</span>
                  <span className="text-sm text-muted-foreground mb-1">across all queries</span>
                </div>
                <div className="mt-3 h-2 bg-mist rounded-full overflow-hidden">
                  <motion.div
                    className="h-full bg-sage rounded-full"
                    initial={{ width: 0 }}
                    animate={{ width: `${stats.avgConfidence}%` }}
                    transition={{ duration: 0.5, delay: 0.2 }}
                  />
                </div>
              </div>

              {/* Recent Activity */}
              {history.length > 0 && (
                <div className="mt-6">
                  <div className="flex items-center gap-2 mb-3">
                    <Clock className="w-4 h-4 text-forest" />
                    <h3 className="text-sm font-medium text-forest">Recent Activity</h3>
                  </div>
                  <div className="space-y-2 max-h-40 overflow-y-auto">
                    {history.slice(0, 5).map((item) => (
                      <div key={item.id} className="flex items-center gap-3 text-sm p-2 rounded-lg hover:bg-foam">
                        <span className={`w-2 h-2 rounded-full ${
                          item.status === "answered" ? "bg-confidence-hi" :
                          item.status === "escalated" ? "bg-amber-caution" : "bg-crimson-alert"
                        }`} />
                        <span className="text-slate truncate flex-1">{item.query}</span>
                        <span className="text-xs text-muted-foreground">
                          {new Date(item.timestamp).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {history.length === 0 && (
                <div className="text-center py-8 text-muted-foreground">
                  <Activity className="w-10 h-10 mx-auto mb-2 opacity-30" />
                  <p className="text-sm">No queries yet. Start by asking a medical question!</p>
                </div>
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
