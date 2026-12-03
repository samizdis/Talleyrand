import { FC, useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import { useGraphStructureStore } from '../../stores/graphStructureStore';
import { useNodeContentStore } from '../../stores/nodeContentStore';
import { useResearchStore } from '../../stores/researchStore';
import type { Flag } from '../../types';
import { displayName } from '../../utils/people';

const NO_FLAGS: Flag[] = [];

export const FlagIcon: FC<{ className?: string }> = ({ className = 'h-3.5 w-3.5' }) => (
  <svg className={className} fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth={2}
      d="M4 21V4m0 1h11l-1.5 4L15 13H4"
    />
  </svg>
);

/**
 * Flags on a question: "have a look at this one", from one person on the case
 * to another, with an optional note. A flag stays open until someone marks it
 * done. Only shown on a case more than one person works in — there is nobody
 * to flag a question for otherwise.
 */
export const QuestionFlags: FC<{ nodeId: string }> = ({ nodeId }) => {
  const { user } = useAuth();
  const meId = user?.email ?? null;
  const ownerId = useGraphStructureStore(s => s.ownerId);
  const memberIds = useGraphStructureStore(s => s.memberIds);
  const flags = useNodeContentStore(s => s.nodeContents[nodeId]?.flags ?? NO_FLAGS);
  const flagQuestion = useResearchStore(s => s.flagQuestion);
  const setFlagDone = useResearchStore(s => s.setFlagDone);
  const removeFlag = useResearchStore(s => s.removeFlag);

  const [composing, setComposing] = useState(false);
  const [note, setNote] = useState('');
  const [chosen, setChosen] = useState<string | null>(null);

  if (!meId || !ownerId) return null;
  const others = [ownerId, ...memberIds].filter(id => id !== meId);
  if (others.length === 0 && flags.length === 0) return null;

  const to = chosen && others.includes(chosen) ? chosen : (others[0] ?? null);
  const who = (id: string) => (id === meId ? 'you' : displayName(id));

  const submit = () => {
    if (!to) return;
    flagQuestion(nodeId, to, note);
    setNote('');
    setComposing(false);
  };

  return (
    <div className="mb-2 mt-1 flex flex-col items-end gap-1">
      {flags.map(flag => {
        const open = !flag.doneAt;
        const forMe = flag.to === meId;
        return (
          <div
            key={flag.id}
            className={`flex max-w-[85%] items-start gap-2 rounded-lg border px-2.5 py-1.5 font-serif text-[12.5px] leading-snug ${
              !open
                ? 'border-stone-200 bg-transparent text-stone-400'
                : forMe
                  ? 'border-orange-300 bg-orange-50 text-stone-800'
                  : 'border-stone-300 bg-white text-stone-700'
            }`}
            data-testid="question-flag"
          >
            <span className={`mt-0.5 flex-shrink-0 ${open && forMe ? 'text-orange-600' : ''}`}>
              <FlagIcon />
            </span>
            <span className="min-w-0">
              <span className={open ? 'font-medium' : ''}>
                {flag.by === meId ? 'You' : displayName(flag.by)} flagged this for {who(flag.to)}
              </span>
              {flag.note && <span className="whitespace-pre-wrap"> — {flag.note}</span>}
              {!open && <span> · done{flag.doneBy ? ` (${who(flag.doneBy)})` : ''}</span>}
            </span>
            <span className="ml-1 flex flex-shrink-0 items-center gap-1">
              <button
                onClick={() => setFlagDone(nodeId, flag.id, open)}
                className={`rounded px-1.5 py-0.5 text-[11px] transition-colors ${
                  open
                    ? 'bg-stone-900 text-stone-50 hover:bg-stone-700'
                    : 'text-stone-400 hover:bg-stone-200/70 hover:text-stone-700'
                }`}
              >
                {open ? 'Done' : 'Reopen'}
              </button>
              {flag.by === meId && (
                <button
                  onClick={() => removeFlag(nodeId, flag.id)}
                  className="rounded px-1 text-stone-400 transition-colors hover:bg-stone-200/70 hover:text-rose-600"
                  data-tooltip="Remove this flag"
                  aria-label="Remove this flag"
                >
                  ×
                </button>
              )}
            </span>
          </div>
        );
      })}

      {others.length > 0 &&
        (composing ? (
          <div className="flex w-full max-w-[85%] items-center gap-1.5 rounded-lg border border-stone-300 bg-white px-2 py-1.5">
            <span className="flex-shrink-0 text-stone-500">
              <FlagIcon />
            </span>
            {others.length > 1 ? (
              <select
                value={to ?? ''}
                onChange={event => setChosen(event.target.value)}
                className="flex-shrink-0 rounded border border-stone-200 bg-white px-1 py-0.5 font-serif text-[12.5px] text-stone-700"
              >
                {others.map(id => (
                  <option key={id} value={id}>
                    for {displayName(id)}
                  </option>
                ))}
              </select>
            ) : (
              <span className="flex-shrink-0 font-serif text-[12.5px] text-stone-600">
                for {to ? displayName(to) : ''}
              </span>
            )}
            <input
              autoFocus
              value={note}
              onChange={event => setNote(event.target.value)}
              onKeyDown={event => {
                if (event.key === 'Enter') submit();
                if (event.key === 'Escape') {
                  event.stopPropagation();
                  setComposing(false);
                }
              }}
              placeholder="Add a note (optional) — Enter to flag"
              className="min-w-0 flex-1 bg-transparent font-serif text-[12.5px] text-stone-800 placeholder:text-stone-400 focus:outline-none"
              data-testid="flag-note"
            />
            <button
              onClick={submit}
              className="flex-shrink-0 rounded bg-stone-900 px-2 py-0.5 text-[11px] text-stone-50 transition-colors hover:bg-stone-700"
            >
              Flag
            </button>
          </div>
        ) : (
          <button
            onClick={() => setComposing(true)}
            className="flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] text-stone-400 transition-colors hover:bg-stone-200/60 hover:text-stone-700"
            data-testid="flag-question"
          >
            <FlagIcon className="h-3 w-3" />
            {others.length === 1 ? `Flag for ${displayName(others[0])}` : 'Flag for someone'}
          </button>
        ))}
    </div>
  );
};
