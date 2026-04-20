"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BookMarked,
  Download,
  Copy,
  Check,
  FileText,
  Link2,
  Filter,
  Search,
  Trash2,
  ExternalLink,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

interface Citation {
  id: string;
  title: string;
  authors: string;
  journal: string;
  year: number;
  doi: string;
  type: "article" | "review" | "meta-analysis" | "guideline";
  addedDate: Date;
}

const mockCitations: Citation[] = [
  {
    id: "1",
    title: "Comparative Effectiveness of SGLT2 Inhibitors vs GLP-1 Receptor Agonists",
    authors: "Chen Y, Williams R, Johnson M",
    journal: "N Engl J Med",
    year: 2024,
    doi: "10.1056/NEJMoa2312456",
    type: "article",
    addedDate: new Date("2024-03-15"),
  },
  {
    id: "2",
    title: "2024 ESC Guidelines for the Management of Acute Coronary Syndromes",
    authors: "Byrne RA, Rossello X, Coughlan JJ, et al.",
    journal: "Eur Heart J",
    year: 2024,
    doi: "10.1093/eurheartj/ehad456",
    type: "guideline",
    addedDate: new Date("2024-03-10"),
  },
  {
    id: "3",
    title: "Immunotherapy in Advanced Non-Small Cell Lung Cancer: A Meta-Analysis",
    authors: "Park JH, Lee SK, Kim MN",
    journal: "J Clin Oncol",
    year: 2023,
    doi: "10.1200/JCO.23.01234",
    type: "meta-analysis",
    addedDate: new Date("2024-03-08"),
  },
];

const citationFormats = [
  { id: "apa", name: "APA 7th" },
  { id: "vancouver", name: "Vancouver" },
  { id: "harvard", name: "Harvard" },
  { id: "chicago", name: "Chicago" },
];

export function CitationManager() {
  const [citations, setCitations] = useState(mockCitations);
  const [selectedCitations, setSelectedCitations] = useState<string[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [selectedFormat, setSelectedFormat] = useState("vancouver");

  const filteredCitations = citations.filter(
    (c) =>
      c.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      c.authors.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const toggleSelect = (id: string) => {
    setSelectedCitations((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const selectAll = () => {
    if (selectedCitations.length === citations.length) {
      setSelectedCitations([]);
    } else {
      setSelectedCitations(citations.map((c) => c.id));
    }
  };

  const copyFormatted = (citation: Citation) => {
    const formatted = `${citation.authors}. ${citation.title}. ${citation.journal}. ${citation.year}. doi:${citation.doi}`;
    navigator.clipboard.writeText(formatted);
    setCopiedId(citation.id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const deleteCitations = () => {
    setCitations((prev) => prev.filter((c) => !selectedCitations.includes(c.id)));
    setSelectedCitations([]);
  };

  const typeColors = {
    article: "bg-info-blue/20 text-info-blue",
    review: "bg-sage/20 text-sage",
    "meta-analysis": "bg-amber-caution/20 text-amber-caution",
    guideline: "bg-confidence-hi/20 text-confidence-hi",
  };

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-3xl text-foam mb-2">Citation Manager</h1>
          <p className="text-mist">Manage and export your references in multiple formats</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedFormat}
            onChange={(e) => setSelectedFormat(e.target.value)}
            className="bg-[#142A1D] border border-[#2E4A3A] rounded-lg px-3 py-2 text-sm text-foam"
          >
            {citationFormats.map((format) => (
              <option key={format.id} value={format.id}>
                {format.name}
              </option>
            ))}
          </select>
          <Button className="bg-sage hover:bg-sage/90 text-[#0D1F15]">
            <Download className="w-4 h-4 mr-2" />
            Export All
          </Button>
        </div>
      </div>

      {/* Search and Actions */}
      <div className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-4 mb-6">
        <div className="flex items-center gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-mist" />
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search citations..."
              className="pl-9 bg-[#1D3326] border-[#2E4A3A] text-foam placeholder:text-mist/60"
            />
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={selectAll}
              className="border-[#2E4A3A] text-mist hover:text-foam"
            >
              {selectedCitations.length === citations.length ? "Deselect All" : "Select All"}
            </Button>
            {selectedCitations.length > 0 && (
              <>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={deleteCitations}
                  className="border-crimson-alert/30 text-crimson-alert hover:bg-crimson-alert/10"
                >
                  <Trash2 className="w-4 h-4 mr-1.5" />
                  Delete ({selectedCitations.length})
                </Button>
                <Button size="sm" className="bg-sage hover:bg-sage/90 text-[#0D1F15]">
                  <Download className="w-4 h-4 mr-1.5" />
                  Export Selected
                </Button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Citations List */}
      <div className="space-y-3">
        {filteredCitations.map((citation, index) => (
          <motion.div
            key={citation.id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
            className={cn(
              "bg-[#142A1D] border rounded-xl p-4 transition-all",
              selectedCitations.includes(citation.id)
                ? "border-sage ring-1 ring-sage/30"
                : "border-[#2E4A3A] hover:border-sage/50"
            )}
          >
            <div className="flex items-start gap-4">
              <button
                onClick={() => toggleSelect(citation.id)}
                className={cn(
                  "w-5 h-5 rounded border-2 mt-1 flex items-center justify-center transition-colors",
                  selectedCitations.includes(citation.id)
                    ? "bg-sage border-sage"
                    : "border-[#2E4A3A] hover:border-sage"
                )}
              >
                {selectedCitations.includes(citation.id) && (
                  <Check className="w-3 h-3 text-[#0D1F15]" />
                )}
              </button>

              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-2">
                  <span className={cn("px-2 py-0.5 text-xs font-medium rounded capitalize", typeColors[citation.type])}>
                    {citation.type}
                  </span>
                  <span className="text-xs text-mist">{citation.journal} ({citation.year})</span>
                </div>
                <h3 className="text-foam font-medium mb-1">{citation.title}</h3>
                <p className="text-sm text-mist mb-2">{citation.authors}</p>
                <div className="flex items-center gap-3 text-xs text-mist">
                  <span className="flex items-center gap-1">
                    <Link2 className="w-3.5 h-3.5" />
                    {citation.doi}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => copyFormatted(citation)}
                  className="text-mist hover:text-foam"
                >
                  {copiedId === citation.id ? (
                    <Check className="w-4 h-4 text-confidence-hi" />
                  ) : (
                    <Copy className="w-4 h-4" />
                  )}
                </Button>
                <Button variant="ghost" size="icon" className="text-mist hover:text-foam">
                  <ExternalLink className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </motion.div>
        ))}
      </div>

      {filteredCitations.length === 0 && (
        <div className="text-center py-16 bg-[#142A1D] border border-[#2E4A3A] rounded-xl">
          <BookMarked className="w-12 h-12 text-mist/40 mx-auto mb-4" />
          <h3 className="text-lg text-foam mb-2">No citations found</h3>
          <p className="text-mist text-sm">Add papers from your research to manage citations here.</p>
        </div>
      )}
    </div>
  );
}
