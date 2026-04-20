"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  StickyNote,
  Plus,
  Search,
  Tag,
  Calendar,
  MoreVertical,
  Trash2,
  Edit2,
  Pin,
  Check,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

interface Note {
  id: string;
  title: string;
  content: string;
  tags: string[];
  createdAt: Date;
  updatedAt: Date;
  isPinned: boolean;
  color: string;
}

const mockNotes: Note[] = [
  {
    id: "1",
    title: "Key findings: SGLT2i meta-analysis",
    content: "Meta-analysis of 6 RCTs shows 23% reduction in MACE with SGLT2i. NNT = 39 over 3.5 years. Consistent benefit regardless of baseline HbA1c. Need to discuss with cardiology team regarding protocol updates.",
    tags: ["diabetes", "cardiology", "meta-analysis"],
    createdAt: new Date("2024-03-15"),
    updatedAt: new Date("2024-03-15"),
    isPinned: true,
    color: "#4CAF7D",
  },
  {
    id: "2",
    title: "Patient case: Complex heart failure",
    content: "68yo M with HFrEF (EF 30%), T2DM, CKD stage 3b. Current meds: carvedilol, lisinopril, spironolactone. Consider adding dapagliflozin based on DAPA-HF data. Check K+ and eGFR in 2 weeks.",
    tags: ["heart failure", "case note", "diabetes"],
    createdAt: new Date("2024-03-14"),
    updatedAt: new Date("2024-03-14"),
    isPinned: false,
    color: "#2980B9",
  },
  {
    id: "3",
    title: "Research idea: Polypharmacy in elderly",
    content: "Potential systematic review on deprescribing strategies in elderly diabetics. Key questions: optimal HbA1c targets, statin discontinuation criteria, BP targets. Collaborate with geriatrics?",
    tags: ["research", "elderly", "diabetes"],
    createdAt: new Date("2024-03-10"),
    updatedAt: new Date("2024-03-12"),
    isPinned: false,
    color: "#E8A317",
  },
];

const colorOptions = ["#4CAF7D", "#2980B9", "#E8A317", "#C0392B", "#8E44AD", "#1ABC9C"];

export function ResearchNotes() {
  const [notes, setNotes] = useState(mockNotes);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedTag, setSelectedTag] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [editingNote, setEditingNote] = useState<Note | null>(null);
  const [newNote, setNewNote] = useState({ title: "", content: "", tags: "", color: "#4CAF7D" });

  const allTags = Array.from(new Set(notes.flatMap((n) => n.tags)));

  const filteredNotes = notes
    .filter((n) => {
      const matchesSearch =
        n.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
        n.content.toLowerCase().includes(searchQuery.toLowerCase());
      const matchesTag = !selectedTag || n.tags.includes(selectedTag);
      return matchesSearch && matchesTag;
    })
    .sort((a, b) => {
      if (a.isPinned && !b.isPinned) return -1;
      if (!a.isPinned && b.isPinned) return 1;
      return b.updatedAt.getTime() - a.updatedAt.getTime();
    });

  const createNote = () => {
    if (!newNote.title.trim()) return;
    const note: Note = {
      id: Date.now().toString(),
      title: newNote.title,
      content: newNote.content,
      tags: newNote.tags.split(",").map((t) => t.trim()).filter(Boolean),
      createdAt: new Date(),
      updatedAt: new Date(),
      isPinned: false,
      color: newNote.color,
    };
    setNotes([note, ...notes]);
    setNewNote({ title: "", content: "", tags: "", color: "#4CAF7D" });
    setIsCreating(false);
  };

  const deleteNote = (id: string) => {
    setNotes(notes.filter((n) => n.id !== id));
  };

  const togglePin = (id: string) => {
    setNotes(notes.map((n) => (n.id === id ? { ...n, isPinned: !n.isPinned } : n)));
  };

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-3xl text-foam mb-2">Research Notes</h1>
          <p className="text-mist">Clinical annotations and research ideas</p>
        </div>
        <Button onClick={() => setIsCreating(true)} className="bg-sage hover:bg-sage/90 text-[#0D1F15]">
          <Plus className="w-4 h-4 mr-2" />
          New Note
        </Button>
      </div>

      {/* Search and Filters */}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-mist" />
          <Input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search notes..."
            className="pl-9 bg-[#142A1D] border-[#2E4A3A] text-foam placeholder:text-mist/60"
          />
        </div>
        <div className="flex items-center gap-2 overflow-x-auto pb-2 sm:pb-0">
          <button
            onClick={() => setSelectedTag(null)}
            className={cn(
              "px-3 py-1.5 text-sm rounded-full whitespace-nowrap transition-colors",
              !selectedTag ? "bg-sage text-[#0D1F15]" : "bg-[#142A1D] text-mist hover:text-foam border border-[#2E4A3A]"
            )}
          >
            All
          </button>
          {allTags.map((tag) => (
            <button
              key={tag}
              onClick={() => setSelectedTag(tag === selectedTag ? null : tag)}
              className={cn(
                "px-3 py-1.5 text-sm rounded-full whitespace-nowrap transition-colors",
                selectedTag === tag
                  ? "bg-sage text-[#0D1F15]"
                  : "bg-[#142A1D] text-mist hover:text-foam border border-[#2E4A3A]"
              )}
            >
              {tag}
            </button>
          ))}
        </div>
      </div>

      {/* Create Note Modal */}
      <AnimatePresence>
        {isCreating && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
            onClick={() => setIsCreating(false)}
          >
            <motion.div
              initial={{ scale: 0.95 }}
              animate={{ scale: 1 }}
              exit={{ scale: 0.95 }}
              onClick={(e) => e.stopPropagation()}
              className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-6 w-full max-w-lg"
            >
              <h3 className="text-lg font-medium text-foam mb-4">New Research Note</h3>
              <div className="space-y-4">
                <div>
                  <label className="text-sm text-mist block mb-1.5">Title</label>
                  <Input
                    value={newNote.title}
                    onChange={(e) => setNewNote({ ...newNote, title: e.target.value })}
                    placeholder="Note title"
                    className="bg-[#1D3326] border-[#2E4A3A] text-foam"
                  />
                </div>
                <div>
                  <label className="text-sm text-mist block mb-1.5">Content</label>
                  <textarea
                    value={newNote.content}
                    onChange={(e) => setNewNote({ ...newNote, content: e.target.value })}
                    placeholder="Write your note..."
                    rows={5}
                    className="w-full px-3 py-2 bg-[#1D3326] border border-[#2E4A3A] rounded-lg text-foam placeholder:text-mist/60 resize-none"
                  />
                </div>
                <div>
                  <label className="text-sm text-mist block mb-1.5">Tags (comma separated)</label>
                  <Input
                    value={newNote.tags}
                    onChange={(e) => setNewNote({ ...newNote, tags: e.target.value })}
                    placeholder="diabetes, cardiology, research"
                    className="bg-[#1D3326] border-[#2E4A3A] text-foam"
                  />
                </div>
                <div>
                  <label className="text-sm text-mist block mb-1.5">Color</label>
                  <div className="flex items-center gap-2">
                    {colorOptions.map((color) => (
                      <button
                        key={color}
                        onClick={() => setNewNote({ ...newNote, color })}
                        className={cn(
                          "w-8 h-8 rounded-full transition-transform",
                          newNote.color === color && "ring-2 ring-white ring-offset-2 ring-offset-[#142A1D] scale-110"
                        )}
                        style={{ backgroundColor: color }}
                      />
                    ))}
                  </div>
                </div>
              </div>
              <div className="flex items-center justify-end gap-2 mt-6">
                <Button
                  variant="outline"
                  onClick={() => setIsCreating(false)}
                  className="border-[#2E4A3A] text-mist hover:text-foam"
                >
                  Cancel
                </Button>
                <Button onClick={createNote} className="bg-sage hover:bg-sage/90 text-[#0D1F15]">
                  Create Note
                </Button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Notes Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filteredNotes.map((note, index) => (
          <motion.div
            key={note.id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
            className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl overflow-hidden hover:border-sage/50 transition-colors group"
          >
            <div className="h-1" style={{ backgroundColor: note.color }} />
            <div className="p-5">
              <div className="flex items-start justify-between gap-2 mb-3">
                <h3 className="text-foam font-medium line-clamp-1">{note.title}</h3>
                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button
                    onClick={() => togglePin(note.id)}
                    className={cn("p-1 rounded transition-colors", note.isPinned ? "text-amber-caution" : "text-mist hover:text-foam")}
                  >
                    <Pin className={cn("w-4 h-4", note.isPinned && "fill-current")} />
                  </button>
                  <button
                    onClick={() => deleteNote(note.id)}
                    className="p-1 rounded text-mist hover:text-crimson-alert transition-colors"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
              <p className="text-sm text-mist line-clamp-4 mb-4">{note.content}</p>
              <div className="flex items-center gap-2 flex-wrap mb-3">
                {note.tags.map((tag) => (
                  <span
                    key={tag}
                    className="px-2 py-0.5 text-xs bg-[#1D3326] text-mist rounded-full"
                  >
                    {tag}
                  </span>
                ))}
              </div>
              <div className="flex items-center gap-2 text-xs text-mist">
                <Calendar className="w-3.5 h-3.5" />
                {note.updatedAt.toLocaleDateString()}
              </div>
            </div>
          </motion.div>
        ))}
      </div>

      {filteredNotes.length === 0 && (
        <div className="text-center py-20 bg-[#142A1D] border border-[#2E4A3A] rounded-xl">
          <StickyNote className="w-12 h-12 text-mist/40 mx-auto mb-4" />
          <h3 className="text-lg text-foam mb-2">No notes found</h3>
          <p className="text-mist text-sm">Create your first research note to get started.</p>
        </div>
      )}
    </div>
  );
}
