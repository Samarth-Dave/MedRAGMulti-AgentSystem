"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  GitCompare,
  Plus,
  X,
  ChevronDown,
  Check,
  AlertTriangle,
  FileText,
  Users,
  Calendar,
  Target,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface Study {
  id: string;
  title: string;
  authors: string;
  year: number;
  journal: string;
  studyType: string;
  sampleSize: number;
  primaryEndpoint: string;
  result: "positive" | "negative" | "neutral";
  effectSize: string;
  confidence: string;
  limitations: string[];
}

const availableStudies: Study[] = [
  {
    id: "1",
    title: "SGLT2i vs GLP-1RA in T2DM with CVD",
    authors: "Chen et al.",
    year: 2024,
    journal: "NEJM",
    studyType: "RCT",
    sampleSize: 8246,
    primaryEndpoint: "MACE (CV death, MI, stroke)",
    result: "positive",
    effectSize: "HR 0.84 (95% CI: 0.76-0.93)",
    confidence: "High",
    limitations: ["Open-label design", "Short follow-up (2.3 years)"],
  },
  {
    id: "2",
    title: "Empagliflozin in HFpEF",
    authors: "Anker et al.",
    year: 2023,
    journal: "Lancet",
    studyType: "RCT",
    sampleSize: 5988,
    primaryEndpoint: "CV death or HF hospitalization",
    result: "positive",
    effectSize: "HR 0.79 (95% CI: 0.69-0.90)",
    confidence: "High",
    limitations: ["Western population predominant"],
  },
  {
    id: "3",
    title: "Tirzepatide vs Semaglutide for Weight",
    authors: "Jastreboff et al.",
    year: 2024,
    journal: "JAMA",
    studyType: "RCT",
    sampleSize: 2539,
    primaryEndpoint: "% weight change at 72 weeks",
    result: "positive",
    effectSize: "-21.1% vs -15.3%, p<0.001",
    confidence: "High",
    limitations: ["Industry funded", "Highly selected population"],
  },
];

export function EvidenceComparison() {
  const [selectedStudies, setSelectedStudies] = useState<Study[]>([]);
  const [showSelector, setShowSelector] = useState(false);

  const addStudy = (study: Study) => {
    if (selectedStudies.length < 4 && !selectedStudies.find((s) => s.id === study.id)) {
      setSelectedStudies([...selectedStudies, study]);
    }
    setShowSelector(false);
  };

  const removeStudy = (id: string) => {
    setSelectedStudies(selectedStudies.filter((s) => s.id !== id));
  };

  const resultColors = {
    positive: "bg-confidence-hi/20 text-confidence-hi border-confidence-hi/30",
    negative: "bg-crimson-alert/20 text-crimson-alert border-crimson-alert/30",
    neutral: "bg-amber-caution/20 text-amber-caution border-amber-caution/30",
  };

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1 className="font-serif text-3xl text-foam mb-2">Evidence Comparison</h1>
        <p className="text-mist">Compare studies side-by-side to evaluate conflicting evidence</p>
      </div>

      {/* Study Selector */}
      {selectedStudies.length < 4 && (
        <div className="mb-6">
          <div className="relative">
            <Button
              onClick={() => setShowSelector(!showSelector)}
              variant="outline"
              className="border-[#2E4A3A] border-dashed text-mist hover:text-foam hover:bg-[#1D3326]"
            >
              <Plus className="w-4 h-4 mr-2" />
              Add Study to Compare
              <ChevronDown className={cn("w-4 h-4 ml-2 transition-transform", showSelector && "rotate-180")} />
            </Button>

            {showSelector && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                className="absolute z-10 mt-2 w-full max-w-lg bg-[#142A1D] border border-[#2E4A3A] rounded-xl shadow-xl overflow-hidden"
              >
                {availableStudies
                  .filter((s) => !selectedStudies.find((sel) => sel.id === s.id))
                  .map((study) => (
                    <button
                      key={study.id}
                      onClick={() => addStudy(study)}
                      className="w-full text-left p-4 hover:bg-[#1D3326] border-b border-[#2E4A3A] last:border-0 transition-colors"
                    >
                      <p className="text-foam font-medium mb-1">{study.title}</p>
                      <p className="text-sm text-mist">
                        {study.authors} - {study.journal} ({study.year})
                      </p>
                    </button>
                  ))}
                {availableStudies.filter((s) => !selectedStudies.find((sel) => sel.id === s.id)).length === 0 && (
                  <p className="p-4 text-mist text-center">All available studies have been added</p>
                )}
              </motion.div>
            )}
          </div>
        </div>
      )}

      {/* Comparison Table */}
      {selectedStudies.length > 0 ? (
        <div className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-[#2E4A3A]">
                  <th className="text-left p-4 text-mist font-medium text-sm w-40">Attribute</th>
                  {selectedStudies.map((study) => (
                    <th key={study.id} className="text-left p-4 min-w-[250px]">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-foam font-medium text-sm line-clamp-2">{study.title}</p>
                          <p className="text-xs text-mist mt-1">{study.journal} ({study.year})</p>
                        </div>
                        <button
                          onClick={() => removeStudy(study.id)}
                          className="text-mist hover:text-crimson-alert transition-colors p-1"
                        >
                          <X className="w-4 h-4" />
                        </button>
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  { key: "studyType", label: "Study Type", icon: FileText },
                  { key: "sampleSize", label: "Sample Size", icon: Users },
                  { key: "primaryEndpoint", label: "Primary Endpoint", icon: Target },
                  { key: "result", label: "Result", icon: Check },
                  { key: "effectSize", label: "Effect Size", icon: Target },
                  { key: "confidence", label: "Confidence", icon: Check },
                  { key: "limitations", label: "Limitations", icon: AlertTriangle },
                ].map((row) => (
                  <tr key={row.key} className="border-b border-[#2E4A3A] last:border-0">
                    <td className="p-4">
                      <div className="flex items-center gap-2 text-mist">
                        <row.icon className="w-4 h-4" />
                        <span className="text-sm">{row.label}</span>
                      </div>
                    </td>
                    {selectedStudies.map((study) => (
                      <td key={study.id} className="p-4">
                        {row.key === "result" ? (
                          <span className={cn("px-2 py-1 text-xs font-medium rounded border capitalize", resultColors[study.result])}>
                            {study.result}
                          </span>
                        ) : row.key === "limitations" ? (
                          <ul className="text-sm text-mist space-y-1">
                            {study.limitations.map((lim, i) => (
                              <li key={i} className="flex items-start gap-1.5">
                                <AlertTriangle className="w-3 h-3 text-amber-caution mt-0.5 flex-shrink-0" />
                                {lim}
                              </li>
                            ))}
                          </ul>
                        ) : row.key === "sampleSize" ? (
                          <span className="text-foam">{study.sampleSize.toLocaleString()}</span>
                        ) : (
                          <span className="text-foam text-sm">{study[row.key as keyof Study] as string}</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="text-center py-20 bg-[#142A1D] border border-[#2E4A3A] rounded-xl">
          <GitCompare className="w-12 h-12 text-mist/40 mx-auto mb-4" />
          <h3 className="text-lg text-foam mb-2">Compare Evidence</h3>
          <p className="text-mist text-sm max-w-md mx-auto mb-6">
            Add studies to compare their methodologies, results, and limitations side-by-side.
          </p>
          <Button
            onClick={() => setShowSelector(true)}
            className="bg-sage hover:bg-sage/90 text-[#0D1F15]"
          >
            <Plus className="w-4 h-4 mr-2" />
            Add First Study
          </Button>
        </div>
      )}

      {/* Summary */}
      {selectedStudies.length >= 2 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-6 bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-6"
        >
          <h3 className="text-foam font-medium mb-4">Evidence Summary</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 bg-[#1D3326] rounded-lg">
              <p className="text-sm text-mist mb-1">Studies Compared</p>
              <p className="text-2xl font-semibold text-foam">{selectedStudies.length}</p>
            </div>
            <div className="p-4 bg-[#1D3326] rounded-lg">
              <p className="text-sm text-mist mb-1">Total Sample Size</p>
              <p className="text-2xl font-semibold text-foam">
                {selectedStudies.reduce((acc, s) => acc + s.sampleSize, 0).toLocaleString()}
              </p>
            </div>
            <div className="p-4 bg-[#1D3326] rounded-lg">
              <p className="text-sm text-mist mb-1">Concordant Results</p>
              <p className="text-2xl font-semibold text-foam">
                {selectedStudies.filter((s) => s.result === selectedStudies[0].result).length}/{selectedStudies.length}
              </p>
            </div>
          </div>
        </motion.div>
      )}
    </div>
  );
}
