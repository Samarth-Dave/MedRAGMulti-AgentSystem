"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BookOpen,
  Search,
  Play,
  FileText,
  ChevronRight,
  Clock,
  Star,
  Bookmark,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

interface Resource {
  id: string;
  title: string;
  description: string;
  type: "article" | "video" | "guide";
  category: string;
  readTime: string;
  saved: boolean;
  featured: boolean;
}

const resources: Resource[] = [
  {
    id: "1",
    title: "Understanding Type 2 Diabetes",
    description: "A comprehensive guide to managing your blood sugar levels and living well with diabetes.",
    type: "guide",
    category: "Diabetes",
    readTime: "15 min read",
    saved: true,
    featured: true,
  },
  {
    id: "2",
    title: "Heart-Healthy Eating Tips",
    description: "Learn about foods that support cardiovascular health and how to incorporate them into your diet.",
    type: "article",
    category: "Heart Health",
    readTime: "8 min read",
    saved: false,
    featured: true,
  },
  {
    id: "3",
    title: "How Blood Pressure Medications Work",
    description: "A simple explanation of different types of blood pressure medications and their effects.",
    type: "video",
    category: "Medications",
    readTime: "5 min watch",
    saved: false,
    featured: false,
  },
  {
    id: "4",
    title: "Exercise and Diabetes Management",
    description: "Safe and effective exercises for people with type 2 diabetes to help control blood sugar.",
    type: "article",
    category: "Diabetes",
    readTime: "10 min read",
    saved: true,
    featured: false,
  },
  {
    id: "5",
    title: "Understanding Your Lab Results",
    description: "Learn what your blood test numbers mean and what ranges are considered healthy.",
    type: "guide",
    category: "General Health",
    readTime: "12 min read",
    saved: false,
    featured: false,
  },
];

const categories = ["All", "Diabetes", "Heart Health", "Medications", "General Health"];

export function HealthEducation() {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [savedResources, setSavedResources] = useState(resources.map(r => ({ id: r.id, saved: r.saved })));

  const filteredResources = resources.filter((r) => {
    const matchesSearch = r.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      r.description.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = selectedCategory === "All" || r.category === selectedCategory;
    return matchesSearch && matchesCategory;
  });

  const toggleSave = (id: string) => {
    setSavedResources(prev => prev.map(r => 
      r.id === id ? { ...r, saved: !r.saved } : r
    ));
  };

  const isSaved = (id: string) => savedResources.find(r => r.id === id)?.saved || false;

  const typeIcons = {
    article: FileText,
    video: Play,
    guide: BookOpen,
  };

  const typeColors = {
    article: "bg-info-blue/20 text-info-blue",
    video: "bg-crimson-alert/20 text-crimson-alert",
    guide: "bg-forest/20 text-forest",
  };

  const featuredResources = resources.filter(r => r.featured);

  return (
    <div className="max-w-4xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1 className="font-serif text-3xl text-forest mb-2">Health Education</h1>
        <p className="text-muted-foreground">Learn about your conditions and how to manage them</p>
      </div>

      {/* Featured Section */}
      <div className="mb-8">
        <h2 className="font-medium text-slate mb-4">Recommended for You</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {featuredResources.map((resource, index) => {
            const Icon = typeIcons[resource.type];
            return (
              <motion.div
                key={resource.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: index * 0.1 }}
                className="bg-gradient-to-br from-forest to-sage rounded-xl p-6 text-white relative overflow-hidden group cursor-pointer"
              >
                <div className="absolute top-4 right-4">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      toggleSave(resource.id);
                    }}
                    className="p-2 rounded-full bg-white/20 hover:bg-white/30 transition-colors"
                  >
                    <Bookmark className={cn("w-4 h-4", isSaved(resource.id) && "fill-current")} />
                  </button>
                </div>
                <div className={cn("w-10 h-10 rounded-lg flex items-center justify-center mb-4 bg-white/20")}>
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-medium text-lg mb-2">{resource.title}</h3>
                <p className="text-white/80 text-sm mb-4 line-clamp-2">{resource.description}</p>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-white/70 flex items-center gap-1">
                    <Clock className="w-4 h-4" />
                    {resource.readTime}
                  </span>
                  <ChevronRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
                </div>
              </motion.div>
            );
          })}
        </div>
      </div>

      {/* Search and Filter */}
      <div className="bg-white border border-mist rounded-xl p-4 mb-6">
        <div className="flex flex-col sm:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search health topics..."
              className="pl-10 border-mist"
            />
          </div>
          <div className="flex items-center gap-2 overflow-x-auto pb-2 sm:pb-0">
            {categories.map((category) => (
              <button
                key={category}
                onClick={() => setSelectedCategory(category)}
                className={cn(
                  "px-3 py-1.5 text-sm rounded-full whitespace-nowrap transition-colors",
                  selectedCategory === category
                    ? "bg-forest text-white"
                    : "bg-foam text-slate hover:bg-mint"
                )}
              >
                {category}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Resources List */}
      <div className="space-y-4">
        {filteredResources.map((resource, index) => {
          const Icon = typeIcons[resource.type];
          return (
            <motion.div
              key={resource.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
              className="bg-white border border-mist rounded-xl p-5 hover:border-forest/30 transition-colors cursor-pointer group"
            >
              <div className="flex items-start gap-4">
                <div className={cn("w-12 h-12 rounded-lg flex items-center justify-center", typeColors[resource.type])}>
                  <Icon className="w-6 h-6" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs px-2 py-0.5 bg-foam text-forest rounded-full">{resource.category}</span>
                    <span className="text-xs text-muted-foreground">{resource.readTime}</span>
                  </div>
                  <h3 className="font-medium text-slate group-hover:text-forest transition-colors mb-1">
                    {resource.title}
                  </h3>
                  <p className="text-sm text-muted-foreground line-clamp-2">{resource.description}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      toggleSave(resource.id);
                    }}
                    className={cn(
                      "p-2 rounded-lg transition-colors",
                      isSaved(resource.id)
                        ? "text-forest bg-foam"
                        : "text-muted-foreground hover:text-forest hover:bg-foam"
                    )}
                  >
                    <Bookmark className={cn("w-5 h-5", isSaved(resource.id) && "fill-current")} />
                  </button>
                  <ChevronRight className="w-5 h-5 text-muted-foreground group-hover:text-forest group-hover:translate-x-1 transition-all" />
                </div>
              </div>
            </motion.div>
          );
        })}
      </div>

      {filteredResources.length === 0 && (
        <div className="text-center py-16 bg-white border border-mist rounded-xl">
          <BookOpen className="w-12 h-12 text-mist mx-auto mb-4" />
          <h3 className="text-lg text-slate mb-2">No resources found</h3>
          <p className="text-muted-foreground text-sm">Try adjusting your search or filters</p>
        </div>
      )}
    </div>
  );
}
