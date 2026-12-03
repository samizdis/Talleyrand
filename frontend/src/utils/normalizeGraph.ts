import { DEFAULT_MODEL, resolveModelId } from '../config/models';
import type { GraphData, NodeContent } from '../types';

/** A question as the stores hold it when nothing has been filled in yet. */
export const createDefaultNodeContent = (nodeId: string): NodeContent => ({
  id: nodeId,
  query: '',
  response: '',
  selectedModel: DEFAULT_MODEL,
  documents: [],
  selectionSuggestions: [],
  selections: [],
  highlights: [],
  flags: [],
  sources: [],
  sourcesFound: 0,
});

/**
 * A case as it comes off the wire (or out of an export file), in the shape
 * the stores hold it. Loading a case and catching up with someone else's
 * changes both go through here, so that what is on screen and what the server
 * sent can be compared like for like.
 */
export function normalizeGraph(data: GraphData): GraphData {
  return {
    id: data.id,
    name: data.name,
    // ?? 0: file exports from before revisions existed load as a new case
    revision: data.revision ?? 0,
    ownerId: data.ownerId ?? null,
    memberIds: data.memberIds ?? [],
    nodes: data.nodes,
    edges: data.edges,
    nodeContents: (data.nodeContents ?? []).map(content => ({
      ...createDefaultNodeContent(content.id),
      ...content,
      // An answered question records the model that wrote its answer and
      // keeps it, retired or not. An unanswered one only carries a request,
      // so a retired model there is pointed at its replacement — the model
      // the backend will actually run — instead of misnaming the answer.
      selectedModel: content.response
        ? content.selectedModel
        : resolveModelId(content.selectedModel),
    })),
    // Defaults normalize legacy file exports
    brief: data.brief ?? '',
    caseDocuments: data.caseDocuments ?? [],
    suggestions: data.suggestions ?? [],
    declinedQuestions: data.declinedQuestions ?? [],
    readHistory: data.readHistory ?? [],
  };
}
