"use client";

import { motion } from "framer-motion";

export function DNAHelix() {
  const helixPoints = Array.from({ length: 12 }, (_, i) => i);

  return (
    <svg
      viewBox="0 0 200 60"
      className="w-48 h-16 mx-auto mb-8"
      aria-hidden="true"
    >
      {/* Left strand */}
      <motion.path
        d="M 20 30 Q 50 10, 80 30 Q 110 50, 140 30 Q 170 10, 180 30"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        className="text-sage"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 2, ease: "easeInOut", repeat: Infinity, repeatType: "reverse" }}
      />
      {/* Right strand */}
      <motion.path
        d="M 20 30 Q 50 50, 80 30 Q 110 10, 140 30 Q 170 50, 180 30"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        className="text-mint"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 2, ease: "easeInOut", repeat: Infinity, repeatType: "reverse", delay: 0.2 }}
      />
      {/* Cross bars */}
      {helixPoints.map((i) => {
        const x = 25 + i * 14;
        const phase = (i / 12) * Math.PI * 2;
        const y1 = 30 + Math.sin(phase) * 15;
        const y2 = 30 - Math.sin(phase) * 15;
        return (
          <motion.line
            key={i}
            x1={x}
            y1={y1}
            x2={x}
            y2={y2}
            stroke="currentColor"
            strokeWidth="1.5"
            className="text-forest/40"
            initial={{ opacity: 0 }}
            animate={{ opacity: [0.3, 0.8, 0.3] }}
            transition={{
              duration: 2,
              repeat: Infinity,
              delay: i * 0.1,
            }}
          />
        );
      })}
    </svg>
  );
}
