"use client";

/**
 * query-cache.ts — IndexedDB-backed query result cache
 *
 * - Keyed by normalized query string (lowercase + trimmed)
 * - TTL: 24 hours (configurable)
 * - Falls back gracefully if IndexedDB is unavailable
 */

import type { QueryResult } from "@/components/medical-qa/types";

const DB_NAME = "medqa-cache";
const STORE_NAME = "query-results";
const DB_VERSION = 1;
const TTL_MS = 24 * 60 * 60 * 1000; // 24 hours

interface CacheEntry {
  key: string;
  result: QueryResult;
  cachedAt: number; // epoch ms
}

// ── DB lifecycle ──────────────────────────────────────────────────────────────

let _db: IDBDatabase | null = null;

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (_db) {
      resolve(_db);
      return;
    }

    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event) => {
      const db = (event.target as IDBOpenDBRequest).result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: "key" });
        store.createIndex("cachedAt", "cachedAt", { unique: false });
      }
    };

    request.onsuccess = (event) => {
      _db = (event.target as IDBOpenDBRequest).result;
      resolve(_db);
    };

    request.onerror = () => reject(request.error);
  });
}

// ── Normalize ─────────────────────────────────────────────────────────────────

export function normalizeQuery(query: string): string {
  return query.trim().toLowerCase().replace(/\s+/g, " ");
}

// ── Public API ────────────────────────────────────────────────────────────────

/** Retrieve a cached result, or null if missing/expired */
export async function getCachedResult(
  query: string
): Promise<QueryResult | null> {
  if (typeof indexedDB === "undefined") return null;

  try {
    const db = await openDB();
    const key = normalizeQuery(query);

    return await new Promise((resolve) => {
      const tx = db.transaction(STORE_NAME, "readonly");
      const req = tx.objectStore(STORE_NAME).get(key);

      req.onsuccess = () => {
        const entry = req.result as CacheEntry | undefined;
        if (!entry) {
          resolve(null);
          return;
        }
        // Check TTL
        if (Date.now() - entry.cachedAt > TTL_MS) {
          resolve(null); // expired — will be overwritten on next query
          return;
        }
        resolve(entry.result);
      };

      req.onerror = () => resolve(null);
    });
  } catch {
    return null;
  }
}

/** Store a result in the cache */
export async function setCachedResult(
  query: string,
  result: QueryResult
): Promise<void> {
  if (typeof indexedDB === "undefined") return;

  // Only cache successful answers (not rejected/escalated)
  if (result.status !== "answered") return;

  try {
    const db = await openDB();
    const key = normalizeQuery(query);
    const entry: CacheEntry = { key, result, cachedAt: Date.now() };

    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      tx.objectStore(STORE_NAME).put(entry);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Cache write failure is non-fatal — silently ignore
  }
}

/** Clear all cached entries (useful for manual refresh) */
export async function clearCache(): Promise<void> {
  if (typeof indexedDB === "undefined") return;

  try {
    const db = await openDB();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      tx.objectStore(STORE_NAME).clear();
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Silently fail
  }

  // Prune expired entries periodically
  await pruneExpired();
}

/** Remove entries older than TTL */
async function pruneExpired(): Promise<void> {
  if (typeof indexedDB === "undefined") return;

  try {
    const db = await openDB();
    const cutoff = Date.now() - TTL_MS;

    await new Promise<void>((resolve) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const index = store.index("cachedAt");
      const range = IDBKeyRange.upperBound(cutoff);
      const req = index.openCursor(range);

      req.onsuccess = (event) => {
        const cursor = (event.target as IDBRequest<IDBCursorWithValue>).result;
        if (cursor) {
          cursor.delete();
          cursor.continue();
        }
      };

      tx.oncomplete = () => resolve();
      tx.onerror = () => resolve(); // non-fatal
    });
  } catch {
    // Silently fail
  }
}
