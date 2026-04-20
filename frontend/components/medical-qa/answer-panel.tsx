"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { AlertTriangle, X, FileText, FlaskConical, RotateCcw, Copy, Check, Share2, Printer, Zap } from "lucide-react";
import { ConfidenceArc } from "./confidence-arc";
import { CitationCard } from "./citation-card";
import { StreamingAnswer } from "./streaming-answer";
import { Button } from "@/components/ui/button";
import type { QueryResult } from "./types";

interface AnswerPanelProps {
  result: QueryResult | null;
  isVisible: boolean;
  onReset?: () => void;
  currentQuery?: string;
  onSubmitSuggestion?: (query: string) => void;
}

const suggestedQueries = [
  "First-line treatments for type 2 diabetes",
  "Drug interactions for warfarin + aspirin",
  "Diagnostic criteria for rheumatoid arthritis",
];

export function AnswerPanel({ result, isVisible, onReset, currentQuery, onSubmitSuggestion }: AnswerPanelProps) {
  const [isCopied, setIsCopied] = useState(false);
  const [showEvidenceDetails, setShowEvidenceDetails] = useState(false);
  
  if (!isVisible || !result) return null;

  const { status, confidenceScore, evidenceGrade, sourcesFound, answer, citations } = result;

  const handleCopyAnswer = async () => {
    const textToCopy = `Query: ${currentQuery || "Medical Query"}\n\nAnswer: ${answer}\n\nCitations:\n${citations
      .map((citation) => {
        const reference = [citation.journal, citation.year].filter(Boolean).join(" ");
        return `[${citation.id}] ${citation.authors} - ${citation.title}${reference ? `. ${reference}` : ""}`;
      })
      .join("\n")}`;
    await navigator.clipboard.writeText(textToCopy);
    setIsCopied(true);
    setTimeout(() => setIsCopied(false), 2000);
  };

  const handleShare = async () => {
    if (navigator.share) {
      await navigator.share({
        title: "MedQA Intelligence Result",
        text: `Query: ${currentQuery}\n\nAnswer: ${answer.slice(0, 200)}...`,
        url: window.location.href,
      });
    } else {
      handleCopyAnswer();
    }
  };

  // Escalated state
  if (status === "escalated") {
    return (
      <motion.section
        className="w-full max-w-4xl mx-auto px-4 py-8"
        initial={{ opacity: 0, y: 40 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.34, 1.56, 0.64, 1] }}
      >
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="flex items-center justify-center w-10 h-10 bg-amber-caution/20 rounded-full">
              <AlertTriangle className="w-5 h-5 text-amber-caution" />
            </div>
            <div>
              <span className="badge-escalated px-3 py-1 text-sm font-medium rounded-full">
                Escalated - Ambiguity Detected
              </span>
            </div>
          </div>

          <p className="text-slate leading-relaxed mb-6">
            {result.escalationReason ||
              "This query contains conflicting evidence signals. Human clinical review is recommended before acting on this information."}
          </p>

          <div className="flex items-center gap-3">
            <Button 
              variant="outline" 
              className="border-amber-300 text-amber-700 hover:bg-amber-100"
              onClick={() => setShowEvidenceDetails(!showEvidenceDetails)}
            >
              {showEvidenceDetails ? "Hide" : "View"} Evidence Conflict Details
            </Button>
            <Button onClick={onReset} className="bg-amber-caution hover:bg-amber-caution/90 text-white">
              Rephrase Query
            </Button>
          </div>
          
          {/* Evidence Details */}
          {showEvidenceDetails && (
            <motion.div
              className="mt-6 p-4 bg-white/60 rounded-xl border border-amber-200"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
            >
              <h4 className="font-medium text-amber-800 mb-3">Conflicting Evidence Analysis</h4>
              <div className="space-y-3 text-sm">
                <div className="flex items-start gap-3 p-3 bg-amber-100/50 rounded-lg">
                  <div className="w-2 h-2 rounded-full bg-confidence-hi mt-1.5" />
                  <div>
                    <span className="font-medium text-slate">Supporting Evidence (3 sources)</span>
                    <p className="text-muted-foreground text-xs mt-1">Meta-analyses from 2020-2023 show positive correlation with controlled conditions.</p>
                  </div>
                </div>
                <div className="flex items-start gap-3 p-3 bg-amber-100/50 rounded-lg">
                  <div className="w-2 h-2 rounded-full bg-crimson-alert mt-1.5" />
                  <div>
                    <span className="font-medium text-slate">Contradicting Evidence (2 sources)</span>
                    <p className="text-muted-foreground text-xs mt-1">Recent RCTs (2024) suggest limited efficacy in real-world populations.</p>
                  </div>
                </div>
                <div className="flex items-start gap-3 p-3 bg-amber-100/50 rounded-lg">
                  <div className="w-2 h-2 rounded-full bg-amber-caution mt-1.5" />
                  <div>
                    <span className="font-medium text-slate">Inconclusive Evidence (4 sources)</span>
                    <p className="text-muted-foreground text-xs mt-1">Observational studies with potential confounding factors detected.</p>
                  </div>
                </div>
              </div>
              <p className="text-xs text-amber-700 mt-4">
                Recommendation: Consult with a medical specialist for personalized guidance based on patient-specific factors.
              </p>
            </motion.div>
          )}
        </div>
      </motion.section>
    );
  }

  // Rejected state
  if (status === "rejected") {
    return (
      <motion.section
        className="w-full max-w-4xl mx-auto px-4 py-8"
        initial={{ opacity: 0, y: 40 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.34, 1.56, 0.64, 1] }}
      >
        <div className="bg-red-50 border border-red-200 rounded-2xl p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="flex items-center justify-center w-10 h-10 bg-crimson-alert/20 rounded-full">
              <X className="w-5 h-5 text-crimson-alert" />
            </div>
            <div>
              <span className="badge-rejected px-3 py-1 text-sm font-medium rounded-full">
                Query Rejected
              </span>
            </div>
          </div>

          <p className="text-slate leading-relaxed mb-4">
            {result.rejectionReason ||
              "This query is outside the medical domain or insufficient evidence was found to respond safely."}
          </p>

          {/* Suggested Queries */}
          <div className="mb-6 p-4 bg-white/60 rounded-xl">
            <p className="text-sm text-slate mb-3">Try one of these medical queries instead:</p>
            <div className="flex flex-wrap gap-2">
              {suggestedQueries.map((query, i) => (
                <button
                  key={i}
                  onClick={() => onSubmitSuggestion?.(query)}
                  className="text-xs px-3 py-2 bg-white border border-mist rounded-lg hover:border-sage hover:bg-foam transition-colors text-slate text-left"
                >
                  {query}
                </button>
              ))}
            </div>
          </div>

          <Button onClick={onReset} className="bg-crimson-alert hover:bg-crimson-alert/90 text-white">
            Try a Different Query
          </Button>
        </div>
      </motion.section>
    );
  }

  // Answered state
  return (
    <motion.section
      className="w-full max-w-4xl mx-auto px-4 py-8"
      initial={{ opacity: 0, y: 40 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: [0.34, 1.56, 0.64, 1] }}
    >
      {/* Action Bar */}
      <div className="flex flex-wrap items-center justify-between mb-4 gap-4 print:hidden">
        <div className="flex items-center gap-3">
          <h2 className="font-serif text-2xl text-forest">Results</h2>
          {result.isCached && (
            <motion.div
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="flex items-center gap-1.5 px-3 py-1 bg-amber-caution/10 text-amber-700 rounded-full text-xs font-medium border border-amber-caution/20 mt-1"
            >
              <Zap className="w-3.5 h-3.5" />
              Served from local cache
            </motion.div>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={handleCopyAnswer}
            className="border-mist hover:border-sage hover:bg-foam"
          >
            {isCopied ? (
              <>
                <Check className="w-4 h-4 mr-1.5 text-confidence-hi" />
                Copied
              </>
            ) : (
              <>
                <Copy className="w-4 h-4 mr-1.5" />
                Copy
              </>
            )}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleShare}
            className="border-mist hover:border-sage hover:bg-foam"
          >
            <Share2 className="w-4 h-4 mr-1.5" />
            Share
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => window.print()}
            className="border-mist hover:border-sage hover:bg-foam"
          >
            <Printer className="w-4 h-4 mr-1.5" />
            Export PDF
          </Button>
          <Button
            onClick={onReset}
            className="bg-forest hover:bg-forest/90 text-white"
            size="sm"
          >
            <RotateCcw className="w-4 h-4 mr-1.5" />
            New Query
          </Button>
        </div>
      </div>

      {/* Print-only query header */}
      <div className="hidden print:block mb-6">
        <h1 className="text-3xl font-serif text-forest mb-2">MedQA Intelligence Report</h1>
        <p className="text-sm text-slate"><strong>Query:</strong> {currentQuery}</p>
        <p className="text-sm text-slate"><strong>Date:</strong> {new Date().toLocaleDateString()}</p>
      </div>

      <div className="bg-white border border-mist rounded-2xl shadow-sm overflow-hidden print:border-none print:shadow-none">
        {/* Stats Header */}
        <div className="grid grid-cols-3 gap-4 p-6 bg-foam/50 border-b border-mist">
          <div className="flex flex-col items-center">
            <span className="text-xs text-muted-foreground mb-2">Confidence Score</span>
            <ConfidenceArc score={confidenceScore} />
          </div>
          <div className="flex flex-col items-center justify-center">
            <span className="text-xs text-muted-foreground mb-2">Evidence Grade</span>
            <div className="flex items-center gap-2">
              <span
                className={`w-4 h-4 rounded-full ${
                  evidenceGrade === "A"
                    ? "bg-confidence-hi"
                    : evidenceGrade === "B"
                    ? "bg-confidence-md"
                    : evidenceGrade === "C"
                    ? "bg-confidence-lo"
                    : "bg-crimson-alert"
                }`}
              />
              <span className="text-2xl font-serif text-forest">Grade {evidenceGrade}</span>
            </div>
          </div>
          <div className="flex flex-col items-center justify-center">
            <span className="text-xs text-muted-foreground mb-2">Sources Found</span>
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-info-blue" />
                <span className="text-sm font-mono">PubMed ({sourcesFound.pubmed})</span>
              </div>
              <div className="flex items-center gap-1.5">
                <FlaskConical className="w-4 h-4 text-sage" />
                <span className="text-sm font-mono">CT ({sourcesFound.clinicalTrials})</span>
              </div>
              <div className="flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-forest" />
                <span className="text-sm font-mono">Guidelines ({sourcesFound.guidelines})</span>
              </div>
            </div>
          </div>
        </div>

        {/* Answer Section */}
        <div className="p-6">
          <h2 className="font-serif text-xl text-forest mb-4">Answer</h2>
          <div className="border-l-2 border-sage pl-4">
            <StreamingAnswer text={answer} />
          </div>
        </div>

        {/* Citations Section */}
        <div className="p-6 pt-0">
          <h3 className="font-serif text-lg text-forest mb-4">Citations</h3>
          <div className="space-y-3">
            {citations.map((citation, index) => (
              <CitationCard key={citation.id} citation={citation} index={index} />
            ))}
          </div>
        </div>

        {/* Medical Disclaimer */}
        <div className="p-4 bg-amber-50 border-t border-amber-200 border-l-4 border-l-amber-caution">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-caution flex-shrink-0 mt-0.5" />
            <div>
              <h4 className="text-sm font-medium text-amber-800 mb-1">Medical Disclaimer</h4>
              <p className="text-xs text-amber-700 leading-relaxed">
                {result.disclaimer ||
                  "This information is for educational purposes only and should not be considered medical advice. Always consult with a qualified healthcare provider before making any medical decisions. Do not disregard professional medical advice or delay seeking treatment based on information provided here."}
              </p>
            </div>
          </div>
        </div>
      </div>
    </motion.section>
  );
}
