import type { GraphData, NodeContent } from '../types';

/**
 * Three-way merge of a case.
 *
 * A case is saved whole, so when two people (or two tabs) work in it at once
 * each holds a copy the other has moved past. Rather than let the later save
 * lose — which is what a whole-case save does on its own — the client folds
 * the two together: `base` is the last state both sides agreed on, `local` is
 * what is on screen, `remote` is what the server holds now. The result keeps
 * every change either side made since `base`.
 *
 * The rules, in order:
 * - anything only one side touched is taken from that side;
 * - a question, edge, document or suggestion deleted on one side stays
 *   deleted, even if the other side changed it meanwhile;
 * - a question asked under one that the other side deleted goes with its
 *   parent, the way deleting a question takes its follow-ups with it;
 * - where both sides changed the same field of the same question, the local
 *   value wins — except highlights, flags and quote anchors, which are merged
 *   entry by entry so two people marking the same answer both keep their marks.
 *
 * Pure and free of runtime imports: it runs on plain case snapshots.
 */

/** Deep equality in which null, undefined and a missing key are the same thing. */
export function looseEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (a == null || b == null) return a == null && b == null;
  if (typeof a !== 'object' || typeof b !== 'object') return false;
  const aIsArray = Array.isArray(a);
  if (aIsArray !== Array.isArray(b)) return false;
  if (aIsArray) {
    const left = a as unknown[];
    const right = b as unknown[];
    if (left.length !== right.length) return false;
    return left.every((item, index) => looseEqual(item, right[index]));
  }
  const left = a as Record<string, unknown>;
  const right = b as Record<string, unknown>;
  for (const key of new Set([...Object.keys(left), ...Object.keys(right)])) {
    if (!looseEqual(left[key], right[key])) return false;
  }
  return true;
}

type MergeItem<T> = (base: T | undefined, local: T, remote: T) => T;

/** Take whichever side changed; the local one if both did. */
function preferChanged<T>(base: T | undefined, local: T, remote: T): T {
  return looseEqual(local, base) ? remote : local;
}

/**
 * Merge two versions of a list whose entries have identities. Entries keep
 * the server's order; what only exists locally is appended in local order.
 */
function mergeKeyed<T>(
  base: T[],
  local: T[],
  remote: T[],
  keyOf: (item: T) => string,
  mergeItem: MergeItem<T> = preferChanged
): T[] {
  const baseByKey = new Map(base.map(item => [keyOf(item), item]));
  const localByKey = new Map(local.map(item => [keyOf(item), item]));
  const remoteKeys = new Set(remote.map(keyOf));

  const merged: T[] = [];
  for (const item of remote) {
    const key = keyOf(item);
    const mine = localByKey.get(key);
    if (mine !== undefined) {
      merged.push(mergeItem(baseByKey.get(key), mine, item));
    } else if (!baseByKey.has(key)) {
      merged.push(item); // added on the other side
    }
    // else: deleted here
  }
  for (const item of local) {
    const key = keyOf(item);
    if (remoteKeys.has(key)) continue;
    if (!baseByKey.has(key)) merged.push(item); // added here
    // else: deleted on the other side
  }
  return merged;
}

const anchorKey = (anchor: { childNodeId?: string; startOffset?: number; endOffset?: number }) =>
  anchor.childNodeId ?? `${anchor.startOffset}:${anchor.endOffset}`;

/** Merge one question field by field. */
function mergeContent(
  base: NodeContent | undefined,
  local: NodeContent,
  remote: NodeContent
): NodeContent {
  const baseFields = (base ?? {}) as unknown as Record<string, unknown>;
  const localFields = local as unknown as Record<string, unknown>;
  const remoteFields = remote as unknown as Record<string, unknown>;
  const merged: Record<string, unknown> = {};

  for (const key of new Set([...Object.keys(localFields), ...Object.keys(remoteFields)])) {
    const mine = localFields[key];
    const theirs = remoteFields[key];
    const before = baseFields[key];
    if (looseEqual(mine, theirs)) {
      merged[key] = mine;
    } else if (looseEqual(mine, before)) {
      merged[key] = theirs;
    } else if (looseEqual(theirs, before)) {
      merged[key] = mine;
    } else if (key === 'highlights') {
      merged[key] = mergeKeyed(
        (before ?? []) as NodeContent['highlights'],
        (mine ?? []) as NodeContent['highlights'],
        (theirs ?? []) as NodeContent['highlights'],
        highlight => highlight.id
      );
    } else if (key === 'flags') {
      merged[key] = mergeKeyed(
        (before ?? []) as NodeContent['flags'],
        (mine ?? []) as NodeContent['flags'],
        (theirs ?? []) as NodeContent['flags'],
        flag => flag.id
      );
    } else if (key === 'selections') {
      merged[key] = mergeKeyed(
        (before ?? []) as NodeContent['selections'],
        (mine ?? []) as NodeContent['selections'],
        (theirs ?? []) as NodeContent['selections'],
        anchorKey
      );
    } else {
      merged[key] = mine;
    }
  }
  return merged as unknown as NodeContent;
}

/** Fold what changed locally and what changed on the server into one case. */
export function mergeGraph(base: GraphData, local: GraphData, remote: GraphData): GraphData {
  let nodes = mergeKeyed(base.nodes, local.nodes, remote.nodes, node => node.id);
  let edges = mergeKeyed(base.edges, local.edges, remote.edges, edge => edge.id);

  // Questions that were there when the two sides last agreed and are gone
  // now. A question filed under one of them meanwhile goes with it.
  const removed = new Set<string>();
  const kept = new Set(nodes.map(node => node.id));
  for (const node of base.nodes) {
    if (!kept.has(node.id)) removed.add(node.id);
  }
  for (let grew = removed.size > 0; grew; ) {
    grew = false;
    for (const edge of edges) {
      if (removed.has(edge.source) && kept.has(edge.target)) {
        kept.delete(edge.target);
        removed.add(edge.target);
        grew = true;
      }
    }
  }
  nodes = nodes.filter(node => kept.has(node.id));

  // An edge needs both its ends, and there is one edge per parent and child.
  const seenPairs = new Set<string>();
  edges = edges.filter(edge => {
    if (removed.has(edge.source) || removed.has(edge.target)) return false;
    const pair = `${edge.source}>${edge.target}`;
    if (seenPairs.has(pair)) return false;
    seenPairs.add(pair);
    return true;
  });

  const nodeContents = mergeKeyed(
    base.nodeContents,
    local.nodeContents,
    remote.nodeContents,
    content => content.id,
    mergeContent
  )
    .filter(content => !removed.has(content.id))
    .map(content => {
      // A quote anchor pointing at a follow-up that is gone marks nothing.
      const selections = content.selections ?? [];
      if (!selections.some(anchor => anchor.childNodeId && removed.has(anchor.childNodeId))) {
        return content;
      }
      return {
        ...content,
        selections: selections.filter(
          anchor => !anchor.childNodeId || !removed.has(anchor.childNodeId)
        ),
      };
    });

  return {
    // What a save cannot change is the server's to say.
    id: remote.id,
    name: remote.name,
    revision: remote.revision,
    ownerId: remote.ownerId,
    memberIds: remote.memberIds,
    nodes,
    edges,
    nodeContents,
    brief: preferChanged(base.brief, local.brief, remote.brief),
    caseDocuments: mergeKeyed(
      base.caseDocuments,
      local.caseDocuments,
      remote.caseDocuments,
      document => document.id
    ),
    suggestions: mergeKeyed(
      base.suggestions,
      local.suggestions,
      remote.suggestions,
      suggestion => suggestion.id
    ).filter(suggestion => !removed.has(suggestion.parentNodeId)),
    declinedQuestions: mergeKeyed(
      base.declinedQuestions,
      local.declinedQuestions,
      remote.declinedQuestions,
      declined => `${declined.declinedAt}|${declined.text}`
    ),
    readHistory: mergeKeyed(
      base.readHistory,
      local.readHistory,
      remote.readHistory,
      event => `${event.nodeId}|${event.by ?? ''}|${event.at}`
    ).filter(event => !removed.has(event.nodeId)),
  };
}

/** Whether two snapshots hold the same case contents (ignoring name and revision). */
export function sameContents(a: GraphData, b: GraphData): boolean {
  return (
    looseEqual(a.nodes, b.nodes) &&
    looseEqual(a.edges, b.edges) &&
    looseEqual(a.nodeContents, b.nodeContents) &&
    a.brief === b.brief &&
    looseEqual(a.caseDocuments, b.caseDocuments) &&
    looseEqual(a.suggestions, b.suggestions) &&
    looseEqual(a.declinedQuestions, b.declinedQuestions) &&
    looseEqual(a.readHistory, b.readHistory)
  );
}
