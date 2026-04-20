"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  Filter,
  Calendar,
  BookOpen,
  Star,
  ExternalLink,
  Plus,
  Download,
  ChevronDown,
  X,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

interface SearchResult {
  id: string;
  title: string;
  authors: string;
  journal: string;
  year: number;
  citations: number;
  evidenceGrade: "A" | "B" | "C";
  abstract: string;
  isSaved: boolean;
}

const mockResults: SearchResult[] = [
  {
    id: "1",
    title: "Comparative Effectiveness of SGLT2 Inhibitors vs GLP-1 Receptor Agonists in Type 2 Diabetes",
    authors: "Chen Y, Williams R, Johnson M, et al.",
    journal: "New England Journal of Medicine",
    year: 2024,
    citations: 342,
    evidenceGrade: "A",
    abstract: "Background: Both SGLT2 inhibitors and GLP-1 receptor agonists have shown cardiovascular benefits in patients with type 2 diabetes. We conducted a head-to-head comparison of these drug classes. Methods: In this randomized trial, we assigned 8,246 patients with type 2 diabetes...",
    isSaved: false,
  },
  {
    id: "2",
    title: "Meta-analysis of Early vs Delayed Intervention in Acute Coronary Syndrome",
    authors: "Smith AB, Brown CD, Davis EF.",
    journal: "The Lancet",
    year: 2024,
    citations: 189,
    evidenceGrade: "A",
    abstract: "Objective: To determine optimal timing of invasive intervention in patients presenting with non-ST-elevation acute coronary syndrome. Data Sources: PubMed, Cochrane Library, and EMBASE from inception to December 2023...",
    isSaved: true,
  },
  {
    id: "3",
    title: "Long-term Outcomes of Immunotherapy in Advanced Non-Small Cell Lung Cancer",
    authors: "Park JH, Lee SK, Kim MN.",
    journal: "Journal of Clinical Oncology",
    year: 2023,
    citations: 567,
    evidenceGrade: "B",
    abstract: "Purpose: To evaluate 5-year survival outcomes and late toxicity profiles in patients with advanced NSCLC treated with immune checkpoint inhibitors. Patients and Methods: This multicenter retrospective cohort study included 2,341 patients...",
    isSaved: false,
  },
];

const filterOptions = {
  dateRange: ["Last 7 days", "Last month", "Last year", "Last 5 years", "All time"],
  evidenceGrade: ["Grade A only", "Grade A & B", "All grades"],
  journalType: ["All journals", "High impact (IF > 10)", "Clinical trials only", "Meta-analyses only"],
  studyType: ["All types", "RCT", "Meta-analysis", "Cohort study", "Case-control", "Review"],
};

export function ResearchSearch() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const [expandedResult, setExpandedResult] = useState<string | null>(null);
  const [filters, setFilters] = useState({
    dateRange: "Last 5 years",
    evidenceGrade: "All grades",
    journalType: "All journals",
    studyType: "All types",
  });

  const handleSearch = () => {
    if (!query.trim()) return;
    setIsSearching(true);
    // Simulate search
    setTimeout(() => {
      setResults(mockResults);
      setIsSearching(false);
    }, 1500);
  };

  const toggleSaveResult = (id: string) => {
    setResults((prev) =>
      prev.map((r) => (r.id === id ? { ...r, isSaved: !r.isSaved } : r))
    );
  };

  const gradeColors = {
    A: "bg-confidence-hi/20 text-confidence-hi border-confidence-hi/30",
    B: "bg-confidence-md/20 text-confidence-md border-confidence-md/30",
    C: "bg-confidence-lo/20 text-confidence-lo border-confidence-lo/30",
  };

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1 className="font-serif text-3xl text-foam mb-2">Research Search</h1>
        <p className="text-mist">Search across PubMed, Cochrane Library, and clinical trials databases</p>
      </div>

      {/* Search Bar */}
      <div className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-4 mb-6">
        <div className="flex items-center gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-mist" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              placeholder="Enter medical query, PICO format, or MeSH terms..."
              className="pl-10 bg-[#1D3326] border-[#2E4A3A] text-foam placeholder:text-mist/60 h-12"
            />
          </div>
          <Button
            onClick={() => setShowFilters(!showFilters)}
            variant="outline"
            className={cn(
              "border-[#2E4A3A] text-mist hover:text-foam hover:bg-[#1D3326]",
              showFilters && "bg-[#1D3326] text-foam"
            )}
          >
            <Filter className="w-4 h-4 mr-2" />
            Filters
            <ChevronDown className={cn("w-4 h-4 ml-2 transition-transform", showFilters && "rotate-180")} />
          </Button>
          <Button onClick={handleSearch} className="bg-sage hover:bg-sage/90 text-[#0D1F15] h-12 px-6">
            <Sparkles className="w-4 h-4 mr-2" />
            Search
          </Button>
        </div>

        {/* Filters */}
        <AnimatePresence>
          {showFilters && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 pt-4 mt-4 border-t border-[#2E4A3A]">
                {Object.entries(filterOptions).map(([key, options]) => (
                  <div key={key}>
                    <label className="text-xs text-mist mb-1.5 block capitalize">
                      {key.replace(/([A-Z])/g, " $1").trim()}
                    </label>
                    <select
                      value={filters[key as keyof typeof filters]}
                      onChange={(e) => setFilters({ ...filters, [key]: e.target.value })}
                      className="w-full bg-[#1D3326] border border-[#2E4A3A] rounded-lg px-3 py-2 text-sm text-foam"
                    >
                      {options.map((opt) => (
                        <option key={opt} value={opt}>{opt}</option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Results */}
      {isSearching ? (
        <div className="flex flex-col items-center justify-center py-20">
          <div className="w-12 h-12 border-3 border-sage border-t-transparent rounded-full animate-spin mb-4" />
          <p className="text-mist">Searching medical literature...</p>
        </div>
      ) : results.length > 0 ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between mb-4">
            <p className="text-sm text-mist">{results.length} results found</p>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" className="border-[#2E4A3A] text-mist hover:text-foam">
                <Download className="w-4 h-4 mr-1.5" />
                Export
              </Button>
            </div>
          </div>

          {results.map((result, index) => (
            <motion.div
              key={result.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.1 }}
              className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl overflow-hidden hover:border-sage/50 transition-colors"
            >
              <div className="p-5">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-2">
                      <span className={cn("px-2 py-0.5 text-xs font-medium rounded border", gradeColors[result.evidenceGrade])}>
                        Grade {result.evidenceGrade}
                      </span>
                      <span className="text-xs text-mist">{result.journal} ({result.year})</span>
                    </div>
                    <h3 className="text-foam font-medium mb-2 line-clamp-2 hover:text-sage cursor-pointer">
                      {result.title}
                    </h3>
                    <p className="text-sm text-mist mb-3">{result.authors}</p>
                    
                    <AnimatePresence>
                      {expandedResult === result.id && (
                        <motion.div
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: "auto", opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          className="overflow-hidden"
                        >
                          <p className="text-sm text-mist/80 mb-4 leading-relaxed">{result.abstract}</p>
                        </motion.div>
                      )}
                    </AnimatePresence>

                    <div className="flex items-center gap-4">
                      <button
                        onClick={() => setExpandedResult(expandedResult === result.id ? null : result.id)}
                        className="text-xs text-sage hover:text-sage/80"
                      >
                        {expandedResult === result.id ? "Hide abstract" : "Show abstract"}
                      </button>
                      <span className="text-xs text-mist flex items-center gap-1">
                        <BookOpen className="w-3.5 h-3.5" />
                        {result.citations} citations
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-col gap-2">
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => toggleSaveResult(result.id)}
                      className={cn(
                        "text-mist hover:text-foam",
                        result.isSaved && "text-amber-caution"
                      )}
                    >
                      <Star className={cn("w-5 h-5", result.isSaved && "fill-current")} />
                    </Button>
                    <Button variant="ghost" size="icon" className="text-mist hover:text-foam">
                      <Plus className="w-5 h-5" />
                    </Button>
                    <Button variant="ghost" size="icon" className="text-mist hover:text-foam">
                      <ExternalLink className="w-5 h-5" />
                    </Button>
                  </div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      ) : (
        <div className="text-center py-20 bg-[#142A1D] border border-[#2E4A3A] rounded-xl">
          <Search className="w-12 h-12 text-mist/40 mx-auto mb-4" />
          <h3 className="text-lg text-foam mb-2">Start your research</h3>
          <p className="text-mist text-sm max-w-md mx-auto">
            Enter a medical query using natural language, PICO format, or MeSH terms to search across multiple databases.
          </p>
          <div className="flex flex-wrap justify-center gap-2 mt-6">
            {["Type 2 diabetes management", "Immunotherapy efficacy", "Heart failure guidelines"].map((term) => (
              <button
                key={term}
                onClick={() => setQuery(term)}
                className="px-3 py-1.5 text-sm bg-[#1D3326] text-mist hover:text-foam rounded-full border border-[#2E4A3A] hover:border-sage/50 transition-colors"
              >
                {term}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
