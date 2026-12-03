import { useEffect, useMemo } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { useGraphStructureStore } from '../stores/graphStructureStore';
import { useInboxStore } from '../stores/inboxStore';
import { useNodeContentStore } from '../stores/nodeContentStore';
import type { FlaggedQuestion } from '../types';

// Flags in other cases only arrive by asking: a case's live stream covers
// that case alone.
const REFRESH_INTERVAL_MS = 60_000;

/**
 * Every open flag addressed to the signed-in person. Flags on the open case
 * come straight from its stores, so raising or clearing one shows at once;
 * the rest are fetched, on mount and every minute while the tab is visible.
 */
export function useFlagsForMe(): FlaggedQuestion[] {
  const { user } = useAuth();
  const meId = user?.email ?? null;
  const fetched = useInboxStore(s => s.flags);
  const openCaseId = useGraphStructureStore(s => s.id);
  const openCaseName = useGraphStructureStore(s => s.name);
  const contents = useNodeContentStore(s => s.nodeContents);

  useEffect(() => {
    if (!meId) return;
    const refresh = () => {
      if (document.visibilityState === 'visible') void useInboxStore.getState().refresh();
    };
    refresh();
    const timer = setInterval(refresh, REFRESH_INTERVAL_MS);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, [meId, openCaseId]);

  return useMemo(() => {
    if (!meId) return [];
    const here: FlaggedQuestion[] = [];
    for (const content of Object.values(contents)) {
      for (const flag of content.flags ?? []) {
        if (flag.to === meId && !flag.doneAt) {
          here.push({
            graphId: openCaseId,
            graphName: openCaseName ?? '',
            nodeId: content.id,
            query: content.query,
            flag,
          });
        }
      }
    }
    const elsewhere = fetched.filter(item => item.graphId !== openCaseId);
    return [...here, ...elsewhere].sort((a, b) => b.flag.createdAt.localeCompare(a.flag.createdAt));
  }, [meId, fetched, contents, openCaseId, openCaseName]);
}
