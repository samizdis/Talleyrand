import { FC, useEffect, useState } from 'react';
import type { Person } from '../types';
import * as autosaveService from '../services/autosaveService';
import { displayName } from '../utils/people';

interface CasePeopleModalProps {
  caseId: string;
  caseName: string;
  ownerId: string;
  memberIds: string[];
  /** The identity of whoever is looking. */
  meId: string;
  /** The owner changed who is on the case. */
  onMembersChanged: (memberIds: string[]) => void;
  /** A member took themselves off the case. */
  onLeft: () => void;
  onClose: () => void;
}

/**
 * Who a case is worked on with. Its owner chooses from the people who have an
 * account on this instance; everyone on a case reads and edits it alike, and
 * sees each other's changes as they happen. A member sees the same list and
 * can take themselves off it.
 */
export const CasePeopleModal: FC<CasePeopleModalProps> = ({
  caseId,
  caseName,
  ownerId,
  memberIds,
  meId,
  onMembersChanged,
  onLeft,
  onClose,
}) => {
  const isOwner = ownerId === meId;
  const [people, setPeople] = useState<Person[] | null>(null);
  const [chosen, setChosen] = useState<string[]>(memberIds);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  useEffect(() => {
    let cancelled = false;
    autosaveService
      .listPeople()
      .then(list => {
        if (!cancelled) setPeople(list);
      })
      .catch(() => {
        if (!cancelled) setPeople([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Everyone who could be on the case, plus anyone who already is but no
  // longer has an account (so the owner can still take them off).
  const others = (people ?? []).filter(person => person.id !== ownerId);
  const candidates: Person[] = [
    ...others,
    ...memberIds
      .filter(id => !others.some(person => person.id === id))
      .map(id => ({ id, name: displayName(id) })),
  ];

  const toggle = (personId: string) => {
    setChosen(current =>
      current.includes(personId) ? current.filter(id => id !== personId) : [...current, personId]
    );
  };

  const unchanged =
    chosen.length === memberIds.length && chosen.every(id => memberIds.includes(id));

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      onMembersChanged(await autosaveService.setCaseMembers(caseId, chosen));
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Try again.');
      setBusy(false);
    }
  };

  const leave = async () => {
    if (!window.confirm(`Leave “${caseName}”? It will disappear from your cases.`)) return;
    setBusy(true);
    setError(null);
    try {
      await autosaveService.leaveCase(caseId);
      onLeft();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Try again.');
      setBusy(false);
    }
  };

  return (
    <div
      className="sheet-overlay-enter fixed inset-0 z-[80] flex items-center justify-center bg-stone-900/40 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md overflow-hidden rounded-2xl bg-paper shadow-2xl"
        onClick={event => event.stopPropagation()}
      >
        <div className="border-b border-stone-200 px-5 py-3">
          <span className="font-serif text-[15px] font-medium text-stone-800">
            People on “{caseName}”
          </span>
        </div>

        <div className="space-y-3 px-5 py-4 font-serif text-[13.5px] leading-relaxed text-stone-600">
          {isOwner ? (
            <p>
              Everyone on a case can read it, ask questions in it and edit it, and sees what the
              others do as it happens. Only you can delete it or change who is on it.
            </p>
          ) : (
            <p>
              This is {displayName(ownerId, people ?? [])}’s case. You can read it, ask questions in
              it and edit it; what each of you does shows up for the others as it happens.
            </p>
          )}

          {people === null ? (
            <p className="text-stone-400">Loading…</p>
          ) : isOwner ? (
            candidates.length === 0 ? (
              <p className="rounded-lg border border-stone-200 bg-white/60 px-3.5 py-3 text-[13px]">
                Nobody else has an account here yet. Once someone is added to this instance’s
                accounts, they will be listed here.
              </p>
            ) : (
              <ul className="overflow-hidden rounded-lg border border-stone-200 bg-white/60">
                {candidates.map(person => (
                  <li key={person.id} className="border-b border-stone-200 last:border-b-0">
                    <label className="flex cursor-pointer items-center gap-2.5 px-3.5 py-2 hover:bg-white">
                      <input
                        type="checkbox"
                        className="h-3.5 w-3.5 accent-stone-800"
                        checked={chosen.includes(person.id)}
                        onChange={() => toggle(person.id)}
                        disabled={busy}
                      />
                      <span className="text-stone-800">{person.name}</span>
                    </label>
                  </li>
                ))}
              </ul>
            )
          ) : (
            <ul className="overflow-hidden rounded-lg border border-stone-200 bg-white/60">
              {[ownerId, ...memberIds].map(personId => (
                <li
                  key={personId}
                  className="flex items-center justify-between border-b border-stone-200 px-3.5 py-2 last:border-b-0"
                >
                  <span className="text-stone-800">
                    {displayName(personId, people)}
                    {personId === meId && <span className="text-stone-400"> (you)</span>}
                  </span>
                  {personId === ownerId && (
                    <span className="text-[11px] uppercase tracking-[0.12em] text-stone-400">
                      Owner
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}

          {error && <p className="text-[13px] text-rose-700">{error}</p>}
        </div>

        <div className="flex items-center justify-between gap-2 border-t border-stone-200 px-5 py-3">
          <div>
            {!isOwner && (
              <button
                onClick={leave}
                disabled={busy}
                className="rounded-md px-3 py-1.5 font-serif text-[13px] text-rose-700 transition-colors hover:bg-rose-50 disabled:opacity-50"
              >
                Leave this case
              </button>
            )}
          </div>
          <div className="flex gap-2">
            <button
              onClick={onClose}
              className="rounded-md px-3 py-1.5 font-serif text-[13px] text-stone-600 transition-colors hover:bg-stone-200/70 hover:text-stone-900"
            >
              {isOwner ? 'Cancel' : 'Close'}
            </button>
            {isOwner && (
              <button
                onClick={save}
                disabled={busy || unchanged || people === null}
                className="rounded-md bg-stone-900 px-4 py-1.5 font-serif text-[13px] text-stone-50 transition-colors hover:bg-stone-700 disabled:cursor-not-allowed disabled:bg-stone-300"
              >
                Save
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
