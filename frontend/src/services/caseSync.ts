import type { GraphData, NodeContent } from '../types';
import { useGraphStructureStore } from '../stores/graphStructureStore';
import { useNodeContentStore } from '../stores/nodeContentStore';
import { useResearchStore } from '../stores/researchStore';
import { useUIStateStore } from '../stores/uiStateStore';
import { replaceQuestion } from '../routes/caseNavigation';
import { looseEqual } from '../utils/mergeGraph';

export interface AppliedChanges {
  /** Questions that are open (asked, unanswered) and that this view holds no
   * generation state for — someone else asked or re-asked them. */
  openQuestionsArrived: boolean;
  /** The case's name changed. */
  renamed: boolean;
}

/**
 * Bring the open case up to date with `next` without reloading it.
 *
 * Loading a case resets the view: the cursor, the scroll, the composer, the
 * answers streaming in. Catching up with what someone else just did must do
 * none of that, so this writes only what actually differs and keeps every
 * unchanged entry's identity (nothing re-renders, nothing looks edited).
 * Runtime state survives, except what belonged to questions that are gone.
 *
 * The caller mutes the autosave subscriptions around this: what arrives here
 * came from the server and is not a local edit to save back.
 */
export function applyGraphInPlace(next: GraphData): AppliedChanges {
  const structure = useGraphStructureStore.getState();
  const research = useResearchStore.getState();
  const previousContents = useNodeContentStore.getState().nodeContents;

  const before = new Set(structure.nodes.map(node => node.id));
  const after = new Set(next.nodes.map(node => node.id));
  const removedIds = [...before].filter(id => !after.has(id));

  // Where the reader goes if the question they are on is gone: the nearest
  // question above it that is still there.
  let landing: string | null = null;
  const cursorGone = research.cursorNodeId !== null && !after.has(research.cursorNodeId);
  if (cursorGone) {
    const parentOf = new Map(structure.edges.map(edge => [edge.target, edge.source]));
    const seen = new Set<string>();
    let at = parentOf.get(research.cursorNodeId!);
    while (at !== undefined && !after.has(at) && !seen.has(at)) {
      seen.add(at);
      at = parentOf.get(at);
    }
    landing = at !== undefined && after.has(at) ? at : null;
  }

  // Questions first, then the tree that refers to them.
  const nextContents: Record<string, NodeContent> = {};
  let contentsChanged = Object.keys(previousContents).length !== next.nodeContents.length;
  let openQuestionsArrived = false;
  for (const content of next.nodeContents) {
    const existing = previousContents[content.id];
    if (existing && looseEqual(existing, content)) {
      nextContents[content.id] = existing;
      continue;
    }
    nextContents[content.id] = content;
    contentsChanged = true;
    const isOpen = !!content.query && !content.response;
    const wasOpen = !!existing && !existing.response;
    if (isOpen && !wasOpen && after.has(content.id) && !research.jobs[content.id]) {
      openQuestionsArrived = true;
    }
  }
  if (contentsChanged) {
    useNodeContentStore.setState({ nodeContents: nextContents }, false, 'applyRemote');
  }

  const renamed = structure.name !== next.name;
  useGraphStructureStore.setState(
    {
      name: next.name,
      revision: next.revision,
      ownerId: next.ownerId ?? null,
      memberIds: looseEqual(structure.memberIds, next.memberIds ?? [])
        ? structure.memberIds
        : (next.memberIds ?? []),
      nodes: looseEqual(structure.nodes, next.nodes) ? structure.nodes : next.nodes,
      edges: looseEqual(structure.edges, next.edges) ? structure.edges : next.edges,
    },
    false,
    'applyRemote'
  );

  const removed = new Set(removedIds);
  useResearchStore.setState(
    state => ({
      brief: next.brief,
      caseDocuments: looseEqual(state.caseDocuments, next.caseDocuments)
        ? state.caseDocuments
        : next.caseDocuments,
      suggestions: looseEqual(state.suggestions, next.suggestions)
        ? state.suggestions
        : next.suggestions,
      declinedQuestions: looseEqual(state.declinedQuestions, next.declinedQuestions)
        ? state.declinedQuestions
        : next.declinedQuestions,
      readHistory: looseEqual(state.readHistory, next.readHistory)
        ? state.readHistory
        : next.readHistory,
      ...(removed.size > 0
        ? {
            jobs: withoutKeys(state.jobs, removed),
            streamTexts: withoutKeys(state.streamTexts, removed),
            cheatSheetPending: withoutKeys(state.cheatSheetPending, removed),
            suggestionJobs: Object.fromEntries(
              Object.entries(state.suggestionJobs).filter(
                ([, nodeId]) => nodeId === null || !removed.has(nodeId)
              )
            ),
            visitedTrail: state.visitedTrail.filter(id => !removed.has(id)),
          }
        : {}),
      ...(cursorGone
        ? {
            cursorNodeId: landing,
            // With nowhere obvious to land, let the case view read the
            // address again and resume where the case was left off.
            caseRevision: landing === null ? state.caseRevision + 1 : state.caseRevision,
          }
        : {}),
    }),
    false,
    'applyRemote'
  );

  if (removed.size > 0) {
    const ui = useUIStateStore.getState();
    removed.forEach(id => ui.clearNodeUIState(id));
  }
  // A question that is gone can't stay in the address.
  if (cursorGone && landing !== null && research.caseId) {
    replaceQuestion(research.caseId, landing);
  }

  return { openQuestionsArrived, renamed };
}

function withoutKeys<T>(record: Record<string, T>, keys: Set<string>): Record<string, T> {
  if (!Object.keys(record).some(key => keys.has(key))) return record;
  return Object.fromEntries(Object.entries(record).filter(([key]) => !keys.has(key)));
}
