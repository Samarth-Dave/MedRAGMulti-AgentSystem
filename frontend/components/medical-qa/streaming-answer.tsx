"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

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
    <div className="prose prose-slate prose-sm md:prose-base max-w-none prose-headings:font-serif prose-headings:text-forest prose-a:text-forest prose-a:no-underline hover:prose-a:underline prose-li:marker:text-mint">
      {/* We append a visible cursor text symbol if not complete */}
      <ReactMarkdown remarkPlugins={[remarkGfm]}>
        {displayText + (isComplete ? "" : " ▍")}
      </ReactMarkdown>
    </div>
  );
}
