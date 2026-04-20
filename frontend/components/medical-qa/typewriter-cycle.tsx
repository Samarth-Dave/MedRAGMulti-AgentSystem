"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";

const exampleQueries = [
  "First-line treatments for type 2 diabetes",
  "Drug interactions for warfarin + aspirin",
  "Diagnostic criteria for rheumatoid arthritis",
  "Management of acute myocardial infarction",
];

interface TypewriterCycleProps {
  onSelectQuery?: (query: string) => void;
}

export function TypewriterCycle({ onSelectQuery }: TypewriterCycleProps) {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [displayText, setDisplayText] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    const currentQuery = exampleQueries[currentIndex];
    let timeout: NodeJS.Timeout;

    if (!isDeleting && displayText !== currentQuery) {
      timeout = setTimeout(() => {
        setDisplayText(currentQuery.slice(0, displayText.length + 1));
      }, 50);
    } else if (!isDeleting && displayText === currentQuery) {
      timeout = setTimeout(() => {
        setIsDeleting(true);
      }, 3000);
    } else if (isDeleting && displayText !== "") {
      timeout = setTimeout(() => {
        setDisplayText(displayText.slice(0, -1));
      }, 25);
    } else if (isDeleting && displayText === "") {
      setIsDeleting(false);
      setCurrentIndex((prev) => (prev + 1) % exampleQueries.length);
    }

    return () => clearTimeout(timeout);
  }, [displayText, isDeleting, currentIndex]);

  const handleClick = () => {
    const fullQuery = exampleQueries[currentIndex];
    if (onSelectQuery) {
      onSelectQuery(fullQuery);
    }
  };

  return (
    <div className="mt-4">
      <p className="text-sm text-muted-foreground">
        <span className="text-slate/60">Try: </span>
        <button
          onClick={handleClick}
          className="text-forest font-medium hover:text-sage transition-colors cursor-pointer hover:underline underline-offset-2"
          aria-label={`Use example query: ${exampleQueries[currentIndex]}`}
        >
          &quot;{displayText}
          <motion.span
            className="inline-block w-0.5 h-4 bg-sage ml-0.5 align-middle"
            animate={{ opacity: [1, 0] }}
            transition={{ duration: 0.8, repeat: Infinity }}
          />
          &quot;
        </button>
      </p>
      
      {/* Quick example buttons */}
      <div className="flex flex-wrap justify-center gap-2 mt-3">
        {exampleQueries.map((query, i) => (
          <button
            key={i}
            onClick={() => onSelectQuery?.(query)}
            className={`text-xs px-3 py-1.5 rounded-full border transition-all ${
              i === currentIndex
                ? "border-sage bg-foam text-forest"
                : "border-mist hover:border-sage/50 text-muted-foreground hover:text-forest"
            }`}
          >
            {query.length > 30 ? query.slice(0, 30) + "..." : query}
          </button>
        ))}
      </div>
    </div>
  );
}
