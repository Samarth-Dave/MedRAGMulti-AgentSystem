"use client";

import { motion } from "framer-motion";
import { FileText, BookOpen, Activity } from "lucide-react";
import { Button } from "@/components/ui/button";

interface NavbarProps {
  isApiConnected?: boolean;
  onOpenDashboard?: () => void;
  onOpenDocs?: () => void;
  onOpenStatus?: () => void;
}

export function Navbar({ isApiConnected = true, onOpenDashboard, onOpenDocs, onOpenStatus }: NavbarProps) {
  return (
    <motion.header
      className="sticky top-0 z-50 w-full border-b border-mist bg-white/80 backdrop-blur-md"
      initial={{ opacity: 0, y: -20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
    >
      <div className="flex items-center justify-between h-14 px-4 md:px-6 max-w-7xl mx-auto">
        {/* Logo */}
        <a href="/" className="flex items-center gap-2 group">
          <motion.div
            className="flex items-center justify-center w-8 h-8 bg-forest rounded-lg"
            whileHover={{ rotate: 10 }}
            transition={{ duration: 0.2 }}
          >
            <svg
              viewBox="0 0 24 24"
              className="w-5 h-5 text-white"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              {/* Caduceus-inspired medical icon */}
              <path d="M12 4v16" />
              <path d="M8 8c0-2 2-4 4-4s4 2 4 4-2 4-4 4" />
              <path d="M8 12c0 2 2 4 4 4s4-2 4-4" />
            </svg>
          </motion.div>
          <span className="font-serif text-lg text-forest font-medium hidden sm:inline">
            MedQA Intelligence
          </span>
        </a>

        {/* Navigation */}
        <nav className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            className="text-slate hover:text-forest hover:bg-foam"
            onClick={onOpenDashboard}
          >
            <Activity className="w-4 h-4 mr-1.5" />
            <span className="hidden sm:inline">Dashboard</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-slate hover:text-forest hover:bg-foam"
            onClick={onOpenDocs}
          >
            <BookOpen className="w-4 h-4 mr-1.5" />
            <span className="hidden sm:inline">Docs</span>
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="text-slate hover:text-forest hover:bg-foam"
            onClick={onOpenStatus}
          >
            <FileText className="w-4 h-4 mr-1.5" />
            <span className="hidden sm:inline">Status</span>
          </Button>

          {/* API Status */}
          <div className="flex items-center gap-2 ml-4 pl-4 border-l border-mist">
            <span className="text-xs text-muted-foreground hidden sm:inline">API:</span>
            <div className="flex items-center gap-1.5">
              <motion.div
                className={`w-2 h-2 rounded-full ${
                  isApiConnected ? "bg-confidence-hi" : "bg-crimson-alert"
                }`}
                animate={
                  isApiConnected
                    ? { scale: [1, 1.2, 1], opacity: [1, 0.7, 1] }
                    : {}
                }
                transition={{ duration: 2, repeat: Infinity }}
              />
              <span className="text-xs font-medium text-slate">
                {isApiConnected ? "Connected" : "Disconnected"}
              </span>
            </div>
          </div>
        </nav>
      </div>
    </motion.header>
  );
}
