"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";

interface StreamingAnswerProps {
  text: string;
  speed?: number;
}

export function StreamingAnswer({ text, speed = 15 }: StreamingAnswerProps) {
  const [displayText, setDisplayText] = useState("");
  const [isComplete, setIsComplete] = useState(false);

  useEffect(() => {
    setDisplayText("");
    setIsComplete(false);
    const words = text.split(" ");
    let currentIndex = 0;

    const interval = setInterval(() => {
      if (currentIndex < words.length) {
        setDisplayText((prev) =>
          prev ? `${prev} ${words[currentIndex]}` : words[currentIndex]
        );
        currentIndex++;
      } else {
        setIsComplete(true);
        clearInterval(interval);
      }
    }, speed);

    return () => clearInterval(interval);
  }, [text, speed]);

  return (
    <div className="prose prose-slate prose-sm max-w-none">
      <p className="text-slate leading-relaxed">
        {displayText}
        {!isComplete && (
          <motion.span
            className="inline-block w-0.5 h-4 bg-sage ml-1 align-middle"
            animate={{ opacity: [1, 0] }}
            transition={{ duration: 0.5, repeat: Infinity }}
          />
        )}
      </p>
    </div>
  );
}
