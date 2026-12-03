import type { Flag, GraphData, NodeContent } from '../types';
import { buildQuestionTree } from './questionTree';
import { displayName, listNames } from './people';

/**
 * A case as plain Markdown, for keeping in a notes repository.
 *
 * Unlike the report, nothing here is written by a model: it is the case's own
 * questions, answers and marks, laid out the same way every time. Exporting an
 * unchanged case twice gives the same text byte for byte (no export date, a
 * fixed order), so a commit shows exactly what changed in between.
 */

const NODE_ID_REF = /\[\[([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\]\]/g;

const day = (timestamp: string | null | undefined): string | null =>
  timestamp ? timestamp.slice(0, 10) : null;

const oneLine = (text: string): string => text.replace(/\s+/g, ' ').trim();

const quoted = (text: string): string =>
  text
    .trim()
    .split('\n')
    .map(line => `> ${line}`.trimEnd())
    .join('\n');

function flagLine(flag: Flag): string {
  const note = flag.note ? `: ${oneLine(flag.note)}` : '';
  const state = flag.doneAt
    ? `done ${day(flag.doneAt)}${flag.doneBy ? ` by ${displayName(flag.doneBy)}` : ''}`
    : 'open';
  return `for ${displayName(flag.to)}, from ${displayName(flag.by)}${note} (${state})`;
}

/** File name for a case's export: the same case always lands in the same file. */
export function markdownFilename(caseName: string | null): string {
  const slug = (caseName ?? '')
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60);
  return `${slug || 'case'}.md`;
}

export function caseToMarkdown(graph: GraphData): string {
  const tree = buildQuestionTree(graph.nodes, graph.edges);
  const contentById = new Map<string, NodeContent>(graph.nodeContents.map(c => [c.id, c]));
  const outline = (nodeId: string) => tree.outlineMap.get(nodeId) ?? '?';
  const refs = (text: string) =>
    text.replace(NODE_ID_REF, (_match, nodeId: string) =>
      tree.outlineMap.has(nodeId) ? `[${outline(nodeId)}]` : '(a deleted question)'
    );

  const questions = tree.dfsOrder
    .map(nodeId => contentById.get(nodeId))
    .filter((content): content is NodeContent => content !== undefined);
  const answered = questions.filter(content => content.response);
  const resolved = questions.filter(content => content.resolvedAt);

  const out: string[] = [];
  out.push(`# ${oneLine(graph.name ?? '') || 'Untitled case'}`, '');

  if (graph.ownerId) out.push(`- Owner: ${displayName(graph.ownerId)}`);
  if (graph.memberIds && graph.memberIds.length > 0) {
    out.push(`- With: ${listNames(graph.memberIds.map(id => displayName(id)))}`);
  }
  out.push(
    `- Questions: ${questions.length} (${answered.length} answered, ${resolved.length} resolved)`,
    ''
  );

  if (graph.brief.trim()) {
    out.push('## Brief', '', graph.brief.trim(), '');
  }

  if (graph.caseDocuments.length > 0) {
    out.push('## Documents', '');
    graph.caseDocuments.forEach(document => out.push(`- ${document.name} (${document.type})`));
    out.push('');
  }

  const openFlags = questions.flatMap(content =>
    (content.flags ?? []).filter(flag => !flag.doneAt).map(flag => ({ content, flag }))
  );
  if (openFlags.length > 0) {
    out.push('## Open flags', '');
    openFlags.forEach(({ content, flag }) =>
      out.push(`- [${outline(content.id)}] ${oneLine(content.query)} — ${flagLine(flag)}`)
    );
    out.push('');
  }

  out.push('## Questions', '');
  for (const content of questions) {
    out.push(`### ${outline(content.id)} ${oneLine(content.query) || '(empty question)'}`, '');

    const facts: string[] = [];
    if (content.askedBy) facts.push(`asked by ${displayName(content.askedBy)}`);
    if (content.response) {
      const answeredOn = day(content.answeredAt);
      facts.push(answeredOn ? `answered ${answeredOn}` : 'answered');
      facts.push(content.selectedModel);
    } else {
      facts.push('not answered yet');
    }
    if (content.resolvedAt) facts.push('resolved');
    if (content.lovedAt) {
      facts.push(
        content.lovedBy ? `marked useful by ${displayName(content.lovedBy)}` : 'marked useful'
      );
    }
    out.push(`_${facts.join(' · ')}_`, '');

    if (content.parentSelectedText) {
      out.push(
        'Asked about this passage of the answer above:',
        '',
        quoted(refs(content.parentSelectedText)),
        ''
      );
    }

    if (content.response) {
      out.push(refs(content.response).trim(), '');
    }

    const highlights = content.highlights ?? [];
    if (highlights.length > 0) {
      out.push('**Highlights**', '');
      highlights.forEach(highlight =>
        out.push(
          `- “${oneLine(refs(highlight.text))}”${highlight.by ? ` (${displayName(highlight.by)})` : ''}`
        )
      );
      out.push('');
    }

    const flags = content.flags ?? [];
    if (flags.length > 0) {
      out.push('**Flags**', '');
      flags.forEach(flag => out.push(`- ${flagLine(flag)}`));
      out.push('');
    }

    const cited = (content.sources ?? []).filter(source => source.cited);
    if (cited.length > 0) {
      out.push('**Sources cited**', '');
      cited.forEach(source =>
        out.push(`- ${source.title ? `${oneLine(source.title)} — ` : ''}${source.url}`)
      );
      out.push('');
    }
  }

  const pending = graph.suggestions.filter(suggestion =>
    tree.outlineMap.has(suggestion.parentNodeId)
  );
  if (pending.length > 0) {
    out.push('## Suggested questions not yet taken up', '');
    pending.forEach(suggestion =>
      out.push(`- [under ${outline(suggestion.parentNodeId)}] ${oneLine(suggestion.text)}`)
    );
    out.push('');
  }

  if (graph.declinedQuestions.length > 0) {
    out.push('## Questions turned down', '');
    graph.declinedQuestions.forEach(declined => {
      const why = declined.reason ? ` (${declined.reason.replace(/_/g, ' ')})` : '';
      const who = declined.by ? ` — ${displayName(declined.by)}` : '';
      out.push(`- ${oneLine(declined.text)}${why}${who}`);
    });
    out.push('');
  }

  // Answers are left exactly as written, blank lines and all.
  return `${out.join('\n').trimEnd()}\n`;
}
