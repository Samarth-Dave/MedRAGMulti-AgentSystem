"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, BookOpen, Microscope, Database, Shield, FlaskConical, Lightbulb, AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";

interface DocsModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const agents = [
  {
    icon: Microscope,
    name: "Query Analyzer",
    description: "Uses Natural Language Processing (NLP) and Named Entity Recognition (NER) to extract medical entities, classify query intent, and determine the appropriate retrieval strategy.",
    color: "text-info-blue",
    bgColor: "bg-info-blue/10",
  },
  {
    icon: Database,
    name: "Retrieval Specialist",
    description: "Connects to medical databases including PubMed, ClinicalTrials.gov, and institutional repositories to gather relevant evidence based on extracted entities.",
    color: "text-sage",
    bgColor: "bg-sage/10",
  },
  {
    icon: Shield,
    name: "Validation Specialist",
    description: "Assesses source credibility, checks journal impact factors, identifies potential conflicts of interest, and assigns evidence grades (A/B/C) based on study quality.",
    color: "text-amber-caution",
    bgColor: "bg-amber-caution/10",
  },
  {
    icon: FlaskConical,
    name: "Synthesis Agent",
    description: "Aggregates validated information, generates coherent responses with inline citations, applies safety disclaimers, and formats the final answer.",
    color: "text-forest",
    bgColor: "bg-forest/10",
  },
];

const exampleQueries = [
  "First-line treatments for type 2 diabetes",
  "Drug interactions for warfarin + aspirin",
  "Diagnostic criteria for rheumatoid arthritis",
  "Management of acute myocardial infarction",
];

export function DocsModal({ isOpen, onClose }: DocsModalProps) {
  return (
    <AnimatePresence>
      {isOpen && (
        <>
          <motion.div
            className="fixed inset-0 bg-slate/40 backdrop-blur-sm z-50"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.div
            className="fixed inset-x-4 top-16 bottom-16 max-w-3xl mx-auto bg-white rounded-2xl shadow-xl z-50 overflow-hidden flex flex-col"
            initial={{ opacity: 0, y: -20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -20, scale: 0.95 }}
            transition={{ duration: 0.2 }}
          >
            <div className="flex items-center justify-between p-4 border-b border-mist">
              <div className="flex items-center gap-2">
                <BookOpen className="w-5 h-5 text-forest" />
                <h2 className="font-serif text-xl text-forest">Documentation</h2>
              </div>
              <Button variant="ghost" size="icon" onClick={onClose}>
                <X className="w-4 h-4" />
              </Button>
            </div>

            <div className="flex-1 overflow-y-auto p-6">
              {/* Overview */}
              <section className="mb-8">
                <h3 className="font-serif text-lg text-forest mb-3">Overview</h3>
                <p className="text-slate leading-relaxed">
                  MedQA Intelligence is a multi-agent system designed to provide evidence-backed answers to medical questions. 
                  The system uses a pipeline of 4 specialized AI agents that work together to analyze queries, retrieve evidence, 
                  validate sources, and synthesize comprehensive answers with citations.
                </p>
              </section>

              {/* Agent Pipeline */}
              <section className="mb-8">
                <h3 className="font-serif text-lg text-forest mb-3">Agent Pipeline</h3>
                <div className="space-y-4">
                  {agents.map((agent, i) => {
                    const Icon = agent.icon;
                    return (
                      <motion.div
                        key={agent.name}
                        className="flex gap-4 p-4 rounded-xl border border-mist"
                        initial={{ opacity: 0, x: -20 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: i * 0.1 }}
                      >
                        <div className={`flex-shrink-0 w-10 h-10 rounded-lg ${agent.bgColor} flex items-center justify-center`}>
                          <Icon className={`w-5 h-5 ${agent.color}`} />
                        </div>
                        <div>
                          <h4 className="font-medium text-slate mb-1">{agent.name}</h4>
                          <p className="text-sm text-muted-foreground">{agent.description}</p>
                        </div>
                      </motion.div>
                    );
                  })}
                </div>
              </section>

              {/* Example Queries */}
              <section className="mb-8">
                <div className="flex items-center gap-2 mb-3">
                  <Lightbulb className="w-4 h-4 text-forest" />
                  <h3 className="font-serif text-lg text-forest">Example Queries</h3>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {exampleQueries.map((query, i) => (
                    <div key={i} className="p-3 bg-foam rounded-lg text-sm text-slate">
                      &quot;{query}&quot;
                    </div>
                  ))}
                </div>
              </section>

              {/* Query Types */}
              <section className="mb-8">
                <h3 className="font-serif text-lg text-forest mb-3">Response Types</h3>
                <div className="space-y-3">
                  <div className="flex items-start gap-3 p-3 bg-confidence-hi/10 rounded-lg border border-confidence-hi/30">
                    <div className="w-3 h-3 rounded-full bg-confidence-hi mt-1" />
                    <div>
                      <span className="font-medium text-slate">Answered</span>
                      <p className="text-sm text-muted-foreground">High-confidence response with validated citations</p>
                    </div>
                  </div>
                  <div className="flex items-start gap-3 p-3 bg-amber-caution/10 rounded-lg border border-amber-caution/30">
                    <div className="w-3 h-3 rounded-full bg-amber-caution mt-1" />
                    <div>
                      <span className="font-medium text-slate">Escalated</span>
                      <p className="text-sm text-muted-foreground">Conflicting evidence detected, human review recommended</p>
                    </div>
                  </div>
                  <div className="flex items-start gap-3 p-3 bg-crimson-alert/10 rounded-lg border border-crimson-alert/30">
                    <div className="w-3 h-3 rounded-full bg-crimson-alert mt-1" />
                    <div>
                      <span className="font-medium text-slate">Rejected</span>
                      <p className="text-sm text-muted-foreground">Query outside medical domain or insufficient evidence</p>
                    </div>
                  </div>
                </div>
              </section>

              {/* Disclaimer */}
              <section className="p-4 bg-amber-50 rounded-xl border border-amber-200">
                <div className="flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 text-amber-caution flex-shrink-0 mt-0.5" />
                  <div>
                    <h4 className="font-medium text-amber-800 mb-1">Important Disclaimer</h4>
                    <p className="text-sm text-amber-700">
                      This system is designed for educational and research purposes only. 
                      It should not replace professional medical advice, diagnosis, or treatment. 
                      Always consult qualified healthcare providers for medical decisions.
                    </p>
                  </div>
                </div>
              </section>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
