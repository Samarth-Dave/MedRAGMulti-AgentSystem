"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { ArrowRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";

interface QueryInputProps {
  onSubmit: (query: string) => void;
  onCancel?: () => void;
  isLoading?: boolean;
}

export function QueryInput({ onSubmit, onCancel, isLoading = false }: QueryInputProps) {
  const [query, setQuery] = useState("");
  const [isFocused, setIsFocused] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (isLoading) return;
    if (query.trim()) {
      onSubmit(query.trim());
      setQuery(""); // Clear input after submission
    }
  };

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl mx-auto">
      <motion.div
        className="relative"
        animate={{
          boxShadow: isFocused
            ? "0 0 0 3px rgba(76, 175, 125, 0.25)"
            : "0 0 0 0px rgba(76, 175, 125, 0)",
        }}
        transition={{ duration: 0.2 }}
        style={{ borderRadius: "0.75rem" }}
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => setIsFocused(true)}
          onBlur={() => setIsFocused(false)}
          placeholder="Ask a medical question..."
          className="w-full px-5 py-4 pr-32 text-base bg-white border border-mist rounded-xl focus:outline-none focus:border-sage transition-colors text-slate placeholder:text-slate/50"
          disabled={isLoading}
          aria-label="Enter your medical question"
          suppressHydrationWarning
        />
        <div className="absolute right-2 top-1/2 -translate-y-1/2">
          <Button
            type={isLoading ? "button" : "submit"}
            onClick={isLoading ? onCancel : undefined}
            disabled={!isLoading && !query.trim()}
            className={
              isLoading
                ? "bg-destructive hover:bg-destructive/90 text-white px-5 py-2 rounded-lg transition-all duration-200"
                : "bg-forest hover:bg-forest/90 text-white px-5 py-2 rounded-lg transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
            }
          >
            {isLoading ? (
              <motion.div
                initial={{ scale: 0.9 }}
                animate={{ scale: 1 }}
                transition={{ duration: 0.2 }}
                className="flex items-center gap-2"
              >
                <Loader2 className="w-4 h-4 animate-spin" />
                Cancel
              </motion.div>
            ) : (
              <span className="flex items-center gap-2">
                Analyze
                <ArrowRight className="w-4 h-4" />
              </span>
            )}
          </Button>
        </div>
      </motion.div>
    </form>
  );
}
