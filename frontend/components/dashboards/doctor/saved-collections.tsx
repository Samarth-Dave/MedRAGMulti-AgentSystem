"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  FolderOpen,
  Plus,
  MoreVertical,
  FileText,
  Calendar,
  Users,
  Trash2,
  Edit2,
  Share2,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface Collection {
  id: string;
  name: string;
  description: string;
  itemCount: number;
  lastUpdated: Date;
  shared: boolean;
  color: string;
}

const mockCollections: Collection[] = [
  {
    id: "1",
    name: "Diabetes Research 2024",
    description: "Latest studies on T2DM management and SGLT2 inhibitors",
    itemCount: 24,
    lastUpdated: new Date("2024-03-15"),
    shared: true,
    color: "#4CAF7D",
  },
  {
    id: "2",
    name: "Cardiology Guidelines",
    description: "AHA/ACC guidelines and supporting evidence",
    itemCount: 18,
    lastUpdated: new Date("2024-03-10"),
    shared: false,
    color: "#2980B9",
  },
  {
    id: "3",
    name: "Immunotherapy Papers",
    description: "Checkpoint inhibitors and CAR-T cell therapy",
    itemCount: 31,
    lastUpdated: new Date("2024-03-08"),
    shared: true,
    color: "#E8A317",
  },
  {
    id: "4",
    name: "COVID-19 Long-term Effects",
    description: "Studies on post-acute sequelae of SARS-CoV-2",
    itemCount: 42,
    lastUpdated: new Date("2024-02-28"),
    shared: false,
    color: "#C0392B",
  },
];

export function SavedCollections() {
  const [collections, setCollections] = useState(mockCollections);
  const [selectedCollection, setSelectedCollection] = useState<string | null>(null);
  const [showNewModal, setShowNewModal] = useState(false);

  const deleteCollection = (id: string) => {
    setCollections((prev) => prev.filter((c) => c.id !== id));
  };

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-3xl text-foam mb-2">Saved Collections</h1>
          <p className="text-mist">Organize your research into themed collections</p>
        </div>
        <Button onClick={() => setShowNewModal(true)} className="bg-sage hover:bg-sage/90 text-[#0D1F15]">
          <Plus className="w-4 h-4 mr-2" />
          New Collection
        </Button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        {[
          { label: "Total Collections", value: collections.length, icon: FolderOpen },
          { label: "Total Papers", value: collections.reduce((acc, c) => acc + c.itemCount, 0), icon: FileText },
          { label: "Shared", value: collections.filter((c) => c.shared).length, icon: Users },
          { label: "Last Updated", value: "Today", icon: Calendar },
        ].map((stat, i) => (
          <div key={i} className="bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-sage/20 flex items-center justify-center">
                <stat.icon className="w-5 h-5 text-sage" />
              </div>
              <div>
                <p className="text-2xl font-semibold text-foam">{stat.value}</p>
                <p className="text-xs text-mist">{stat.label}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Collections Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {collections.map((collection, index) => (
          <motion.div
            key={collection.id}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
            className={cn(
              "bg-[#142A1D] border border-[#2E4A3A] rounded-xl p-5 hover:border-sage/50 transition-all cursor-pointer group",
              selectedCollection === collection.id && "border-sage ring-1 ring-sage/30"
            )}
            onClick={() => setSelectedCollection(collection.id)}
          >
            <div className="flex items-start justify-between mb-4">
              <div
                className="w-10 h-10 rounded-lg flex items-center justify-center"
                style={{ backgroundColor: `${collection.color}20` }}
              >
                <FolderOpen className="w-5 h-5" style={{ color: collection.color }} />
              </div>
              <div className="relative">
                <Button
                  variant="ghost"
                  size="icon"
                  className="text-mist hover:text-foam opacity-0 group-hover:opacity-100 transition-opacity"
                  onClick={(e) => {
                    e.stopPropagation();
                  }}
                >
                  <MoreVertical className="w-4 h-4" />
                </Button>
              </div>
            </div>

            <h3 className="text-foam font-medium mb-1">{collection.name}</h3>
            <p className="text-sm text-mist mb-4 line-clamp-2">{collection.description}</p>

            <div className="flex items-center justify-between text-xs text-mist">
              <span className="flex items-center gap-1">
                <FileText className="w-3.5 h-3.5" />
                {collection.itemCount} papers
              </span>
              {collection.shared && (
                <span className="flex items-center gap-1 text-sage">
                  <Users className="w-3.5 h-3.5" />
                  Shared
                </span>
              )}
            </div>

            <div className="flex items-center gap-2 mt-4 pt-4 border-t border-[#2E4A3A]">
              <Button
                variant="ghost"
                size="sm"
                className="flex-1 text-mist hover:text-foam hover:bg-[#1D3326]"
                onClick={(e) => {
                  e.stopPropagation();
                }}
              >
                <Edit2 className="w-3.5 h-3.5 mr-1.5" />
                Edit
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="flex-1 text-mist hover:text-foam hover:bg-[#1D3326]"
                onClick={(e) => {
                  e.stopPropagation();
                }}
              >
                <Share2 className="w-3.5 h-3.5 mr-1.5" />
                Share
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-mist hover:text-crimson-alert hover:bg-crimson-alert/10"
                onClick={(e) => {
                  e.stopPropagation();
                  deleteCollection(collection.id);
                }}
              >
                <Trash2 className="w-3.5 h-3.5" />
              </Button>
            </div>
          </motion.div>
        ))}

        {/* Add New Card */}
        <motion.button
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: collections.length * 0.05 }}
          onClick={() => setShowNewModal(true)}
          className="bg-[#142A1D]/50 border-2 border-dashed border-[#2E4A3A] rounded-xl p-5 hover:border-sage/50 transition-colors flex flex-col items-center justify-center min-h-[200px] group"
        >
          <div className="w-12 h-12 rounded-full bg-[#1D3326] flex items-center justify-center mb-3 group-hover:bg-sage/20 transition-colors">
            <Plus className="w-6 h-6 text-mist group-hover:text-sage transition-colors" />
          </div>
          <p className="text-mist group-hover:text-foam transition-colors">Create new collection</p>
        </motion.button>
      </div>
    </div>
  );
}
