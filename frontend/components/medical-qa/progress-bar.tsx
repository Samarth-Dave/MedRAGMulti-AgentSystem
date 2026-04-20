"use client";

import { motion } from "framer-motion";

interface ProgressBarProps {
  progress: number;
}

export function ProgressBar({ progress }: ProgressBarProps) {
  return (
    <div className="w-full mt-6">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-muted-foreground">Pipeline Progress</span>
        <span className="text-xs font-mono text-forest">{Math.round(progress)}%</span>
      </div>
      <div className="h-2 bg-mist/50 rounded-full overflow-hidden">
        <motion.div
          className="h-full bg-gradient-to-r from-forest to-sage rounded-full"
          initial={{ width: 0 }}
          animate={{ width: `${progress}%` }}
          transition={{ duration: 0.5, ease: "easeOut" }}
        />
      </div>
    </div>
  );
}
