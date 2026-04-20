"use client";

import { useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";

interface AgentTerminalProps {
  logs: string[];
  isExpanded: boolean;
}

export function AgentTerminal({ logs, isExpanded }: AgentTerminalProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <AnimatePresence>
      {isExpanded && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: "auto", opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={{ duration: 0.3 }}
          className="overflow-hidden"
        >
          <div
            ref={scrollRef}
            className="agent-terminal rounded-lg mt-3 p-3 max-h-28 overflow-y-auto text-xs leading-relaxed"
          >
            <AnimatePresence mode="popLayout">
              {logs.map((log, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.15, delay: 0.05 }}
                  className="font-mono"
                >
                  <span className="text-mint/60">&gt; </span>
                  {log}
                </motion.div>
              ))}
            </AnimatePresence>
            {logs.length === 0 && (
              <span className="text-sage/40">Awaiting input...</span>
            )}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
