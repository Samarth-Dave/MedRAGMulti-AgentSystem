"use client";

import { motion, AnimatePresence } from "framer-motion";
import { History, X, Check, AlertTriangle, XCircle, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { HistoryItem } from "./types";
import { cn } from "@/lib/utils";

interface HistorySidebarProps {
  isOpen: boolean;
  onClose: () => void;
  history: HistoryItem[];
  onSelectItem: (item: HistoryItem) => void;
  onDeleteItem?: (id: string) => void;
  onClearHistory?: () => void;
  selectedId?: string;
}

const statusIcons = {
  answered: Check,
  escalated: AlertTriangle,
  rejected: XCircle,
};

const statusClasses = {
  answered: "badge-answered",
  escalated: "badge-escalated",
  rejected: "badge-rejected",
};

export function HistorySidebar({
  isOpen,
  onClose,
  history,
  onSelectItem,
  onDeleteItem,
  onClearHistory,
  selectedId,
}: HistorySidebarProps) {
  // Group history by date
  const groupedHistory = history.reduce((groups, item) => {
    const date = new Date(item.timestamp).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
    if (!groups[date]) {
      groups[date] = [];
    }
    groups[date].push(item);
    return groups;
  }, {} as Record<string, HistoryItem[]>);

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop for mobile */}
          <motion.div
            className="fixed inset-0 bg-slate/20 backdrop-blur-sm z-40 lg:hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />

          {/* Sidebar */}
          <motion.aside
            className="fixed left-0 top-14 bottom-0 w-80 bg-white border-r border-mist z-50 overflow-hidden flex flex-col"
            initial={{ x: -320 }}
            animate={{ x: 0 }}
            exit={{ x: -320 }}
            transition={{ duration: 0.3, ease: "easeOut" }}
          >
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-mist">
              <div className="flex items-center gap-2">
                <History className="w-5 h-5 text-forest" />
                <h2 className="font-serif text-lg text-forest">Query History</h2>
              </div>
              <div className="flex items-center gap-1">
                {history.length > 0 && onClearHistory && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-muted-foreground hover:text-crimson-alert text-xs"
                    onClick={onClearHistory}
                  >
                    <Trash2 className="w-3 h-3 mr-1" />
                    Clear
                  </Button>
                )}
                <Button
                  variant="ghost"
                  size="icon"
                  className="text-muted-foreground hover:text-forest"
                  onClick={onClose}
                >
                  <X className="w-4 h-4" />
                </Button>
              </div>
            </div>

            {/* History List */}
            <div className="flex-1 overflow-y-auto p-4">
              {Object.keys(groupedHistory).length === 0 ? (
                <div className="text-center py-8">
                  <History className="w-10 h-10 text-mist mx-auto mb-3" />
                  <p className="text-sm text-muted-foreground">No queries yet</p>
                  <p className="text-xs text-muted-foreground mt-1">
                    Your query history will appear here
                  </p>
                </div>
              ) : (
                <div className="space-y-6">
                  {Object.entries(groupedHistory).map(([date, items]) => (
                    <div key={date}>
                      <h3 className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">
                        {date}
                      </h3>
                      <div className="space-y-2">
                        {items.map((item) => {
                          const StatusIcon = statusIcons[item.status];
                          return (
                            <motion.div
                              key={item.id}
                              className={cn(
                                "w-full text-left p-3 rounded-lg border transition-all hover:shadow-sm relative group",
                                selectedId === item.id
                                  ? "border-sage bg-foam"
                                  : "border-mist hover:border-sage/50"
                              )}
                              whileHover={{ scale: 1.01 }}
                              whileTap={{ scale: 0.99 }}
                            >
                              <button 
                                className="w-full text-left"
                                onClick={() => onSelectItem(item)}
                              >
                                <div className="flex items-start justify-between gap-2">
                                  <p className="text-sm text-slate line-clamp-2 flex-1 pr-6">
                                    {item.query}
                                  </p>
                                  <span
                                    className={cn(
                                      "flex-shrink-0 flex items-center gap-1 px-2 py-0.5 text-xs rounded-full",
                                      statusClasses[item.status]
                                    )}
                                  >
                                    <StatusIcon className="w-3 h-3" />
                                  </span>
                                </div>
                                <p className="text-xs text-muted-foreground mt-1.5">
                                  {new Date(item.timestamp).toLocaleTimeString("en-US", {
                                    hour: "numeric",
                                    minute: "2-digit",
                                  })}
                                </p>
                              </button>
                              {onDeleteItem && (
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    onDeleteItem(item.id);
                                  }}
                                  className="absolute top-2 right-2 p-1 rounded opacity-0 group-hover:opacity-100 hover:bg-crimson-alert/10 text-muted-foreground hover:text-crimson-alert transition-all"
                                  aria-label="Delete history item"
                                >
                                  <X className="w-3 h-3" />
                                </button>
                              )}
                            </motion.div>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
