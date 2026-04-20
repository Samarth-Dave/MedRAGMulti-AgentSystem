"use client";

import { motion } from "framer-motion";
import { DNAHelix } from "./dna-helix";
import { QueryInput } from "./query-input";
import { TypewriterCycle } from "./typewriter-cycle";

interface HeroSectionProps {
  onSubmit: (query: string) => void;
  onCancel?: () => void;
  isLoading?: boolean;
}

export function HeroSection({ onSubmit, onCancel, isLoading }: HeroSectionProps) {
  const titleWords = ["Medical", "Intelligence", "Query", "System"];

  return (
    <section className="relative min-h-[60vh] flex flex-col items-center justify-center px-4 py-16">
      {/* Animated grid background */}
      <div
        className="absolute inset-0 medical-grid-bg opacity-30 animate-grid-move"
        aria-hidden="true"
      />

      <div className="relative z-10 text-center max-w-3xl mx-auto">
        {/* DNA Helix Animation */}
        <DNAHelix />

        {/* Staggered title reveal */}
        <h1 className="font-serif text-4xl md:text-5xl lg:text-6xl text-forest mb-4 flex flex-wrap justify-center gap-x-3">
          {titleWords.map((word, i) => (
            <motion.span
              key={word}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                duration: 0.5,
                delay: i * 0.1,
                ease: "easeOut",
              }}
            >
              {word}
            </motion.span>
          ))}
        </h1>

        {/* Subtitle */}
        <motion.p
          className="text-lg text-slate/80 mb-10 max-w-xl mx-auto leading-relaxed"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.5 }}
        >
          Evidence-backed answers from 4 specialized agents
        </motion.p>

        {/* Query Input */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.6 }}
        >
          <QueryInput onSubmit={onSubmit} onCancel={onCancel} isLoading={isLoading} />
        </motion.div>

        {/* Typewriter examples */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5, delay: 0.8 }}
        >
          <TypewriterCycle onSelectQuery={onSubmit} />
        </motion.div>
      </div>
    </section>
  );
}
