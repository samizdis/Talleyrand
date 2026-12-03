import { create } from 'zustand';
import type { FlaggedQuestion } from '../types';
import * as autosaveService from '../services/autosaveService';

interface InboxStore {
  /** Open flags addressed to the signed-in person, as the server last reported them. */
  flags: FlaggedQuestion[];
  refresh: () => Promise<void>;
}

/**
 * What other people have flagged for the signed-in person, across all their
 * cases. The open case's own flags are read live from its stores (see
 * useFlagsForMe); this is how flags in the *other* cases are known about.
 */
export const useInboxStore = create<InboxStore>()(set => ({
  flags: [],
  refresh: async () => {
    try {
      set({ flags: await autosaveService.listFlagsForMe() });
    } catch (err) {
      // Not worth interrupting anyone over: the next refresh tries again.
      console.error('Failed to refresh flags:', err);
    }
  },
}));
