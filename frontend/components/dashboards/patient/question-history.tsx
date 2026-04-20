"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  History,
  Search,
  ChevronDown,
  MessageSquare,
  CheckCircle,
  Clock,
  Share2,
  Printer,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

interface Question {
  id: string;
  question: string;
  answer: string;
  date: Date;
  status: "answered" | "pending";
  category: string;
}

const mockQuestions: Question[] = [
  {
    id: "1",
    question: "What are the common side effects of metformin?",
    answer: "Common side effects of metformin include stomach upset, nausea, and diarrhea, especially when starting the medication. These often improve after a few weeks. Taking metformin with food can help reduce stomach issues. Less common side effects include vitamin B12 deficiency with long-term use. If you experience severe symptoms like muscle pain or difficulty breathing, contact your doctor immediately.",
    date: new Date("2024-03-15"),
    status: "answered",
    category: "Medications",
  },
  {
    id: "2",
    question: "Can I take ibuprofen with my blood pressure medication?",
    answer: "NSAIDs like ibuprofen can potentially reduce the effectiveness of blood pressure medications and may affect kidney function, especially with long-term use. It's generally recommended to use acetaminophen (Tylenol) as an alternative for pain relief when taking blood pressure medications. However, occasional short-term use of ibuprofen is usually acceptable. Always consult with your doctor or pharmacist for personalized advice.",
    date: new Date("2024-03-08"),
    status: "answered",
    category: "Drug Interactions",
  },
  {
    id: "3",
    question: "What should my blood sugar levels be before meals?",
    answer: "For most adults with diabetes, target blood sugar levels before meals (fasting) are typically 80-130 mg/dL according to the American Diabetes Association. However, targets can vary based on your age, how long you've had diabetes, and other health conditions. Your doctor may recommend different targets based on your specific situation. It's important to monitor trends over time rather than focusing on individual readings.",
    date: new Date("2024-03-01"),
    status: "answered",
    category: "Diabetes",
  },
  {
    id: "4",
    question: "Is it normal to feel dizzy after taking blood pressure medication?",
    answer: "Some dizziness can occur when starting blood pressure medication or when the dose is adjusted, especially when standing up quickly (orthostatic hypotension). This is because your body is adjusting to lower blood pressure levels. Tips to manage this: rise slowly from sitting or lying positions, stay hydrated, and avoid sudden movements. If dizziness is severe or persistent, contact your healthcare provider as your dosage may need adjustment.",
    date: new Date("2024-02-20"),
    status: "answered",
    category: "Medications",
  },
];

export function QuestionHistory() {
  const [questions] = useState(mockQuestions);
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const filteredQuestions = questions.filter(
    (q) =>
      q.question.toLowerCase().includes(searchQuery.toLowerCase()) ||
      q.answer.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-3xl text-forest mb-2">Question History</h1>
          <p className="text-muted-foreground">Review your past health questions and answers</p>
        </div>
        <Button className="bg-forest hover:bg-forest/90 text-white">
          <MessageSquare className="w-4 h-4 mr-2" />
          Ask New Question
        </Button>
      </div>

      {/* Search */}
      <div className="bg-white border border-mist rounded-xl p-4 mb-6">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
          <Input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search your questions..."
            className="pl-10 border-mist"
          />
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white border border-mist rounded-xl p-4 text-center">
          <p className="text-2xl font-semibold text-forest">{questions.length}</p>
          <p className="text-sm text-muted-foreground">Total Questions</p>
        </div>
        <div className="bg-white border border-mist rounded-xl p-4 text-center">
          <p className="text-2xl font-semibold text-forest">{questions.filter(q => q.status === "answered").length}</p>
          <p className="text-sm text-muted-foreground">Answered</p>
        </div>
        <div className="bg-white border border-mist rounded-xl p-4 text-center">
          <p className="text-2xl font-semibold text-forest">
            {new Set(questions.map(q => q.category)).size}
          </p>
          <p className="text-sm text-muted-foreground">Categories</p>
        </div>
        <div className="bg-white border border-mist rounded-xl p-4 text-center">
          <p className="text-2xl font-semibold text-forest">
            {Math.round((questions.filter(q => q.status === "answered").length / questions.length) * 100)}%
          </p>
          <p className="text-sm text-muted-foreground">Answer Rate</p>
        </div>
      </div>

      {/* Questions List */}
      <div className="space-y-4">
        {filteredQuestions.map((question, index) => (
          <motion.div
            key={question.id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
            className="bg-white border border-mist rounded-xl overflow-hidden"
          >
            <button
              onClick={() => setExpandedId(expandedId === question.id ? null : question.id)}
              className="w-full text-left p-5 hover:bg-foam/30 transition-colors"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="text-xs px-2 py-0.5 bg-foam text-forest rounded-full">{question.category}</span>
                    <span className="text-xs text-muted-foreground">{question.date.toLocaleDateString()}</span>
                    {question.status === "answered" ? (
                      <span className="flex items-center gap-1 text-xs text-forest">
                        <CheckCircle className="w-3 h-3" />
                        Answered
                      </span>
                    ) : (
                      <span className="flex items-center gap-1 text-xs text-amber-caution">
                        <Clock className="w-3 h-3" />
                        Pending
                      </span>
                    )}
                  </div>
                  <h3 className="font-medium text-slate">{question.question}</h3>
                </div>
                <ChevronDown className={cn(
                  "w-5 h-5 text-muted-foreground transition-transform flex-shrink-0",
                  expandedId === question.id && "rotate-180"
                )} />
              </div>
            </button>

            <AnimatePresence>
              {expandedId === question.id && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden"
                >
                  <div className="px-5 pb-5 border-t border-mist pt-4">
                    <div className="bg-foam rounded-lg p-4 mb-4">
                      <p className="text-sm text-slate leading-relaxed">{question.answer}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button variant="outline" size="sm" className="border-mist">
                        <Share2 className="w-4 h-4 mr-1.5" />
                        Share
                      </Button>
                      <Button variant="outline" size="sm" className="border-mist">
                        <Printer className="w-4 h-4 mr-1.5" />
                        Print
                      </Button>
                      <Button variant="outline" size="sm" className="border-mist text-crimson-alert hover:bg-crimson-alert/10">
                        <Trash2 className="w-4 h-4 mr-1.5" />
                        Delete
                      </Button>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        ))}
      </div>

      {filteredQuestions.length === 0 && (
        <div className="text-center py-16 bg-white border border-mist rounded-xl">
          <History className="w-12 h-12 text-mist mx-auto mb-4" />
          <h3 className="text-lg text-slate mb-2">No questions found</h3>
          <p className="text-muted-foreground text-sm">Try a different search term</p>
        </div>
      )}
    </div>
  );
}
