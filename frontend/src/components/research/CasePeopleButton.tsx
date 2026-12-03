import { FC, useState } from 'react';
import { useNavigate } from 'react-router';
import { AUTH_MODE } from '../../config/constants';
import { useAuth } from '../../contexts/AuthContext';
import { useGraphStructureStore } from '../../stores/graphStructureStore';
import { useResearchStore } from '../../stores/researchStore';
import { displayName, listNames } from '../../utils/people';
import { CasePeopleModal } from '../CasePeopleModal';

/**
 * Who else is on the open case, in the case header. Says so at rest — a case
 * someone else can read and change should never look like a private one —
 * and opens the list of people.
 */
export const CasePeopleButton: FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const caseId = useGraphStructureStore(s => s.id);
  const caseName = useGraphStructureStore(s => s.name);
  const ownerId = useGraphStructureStore(s => s.ownerId);
  const memberIds = useGraphStructureStore(s => s.memberIds);
  const presentIds = useResearchStore(s => s.presentIds);
  const [open, setOpen] = useState(false);

  // A single-account instance has nobody to work with.
  if (AUTH_MODE === 'local' || !user || !ownerId) return null;

  const meId = user.email;
  const others = [ownerId, ...memberIds].filter(id => id !== meId).map(id => displayName(id));
  const isShared = others.length > 0;
  // Who else has it open this minute.
  const here = presentIds.filter(id => id !== meId).map(id => displayName(id));

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className={`flex flex-shrink-0 items-center gap-1 rounded-md px-1.5 py-1 font-serif text-[13px] transition-colors hover:bg-stone-200/60 ${
          isShared ? 'text-orange-700 hover:text-orange-800' : 'text-stone-400 hover:text-stone-700'
        }`}
        data-testid="case-people"
        data-tooltip={
          here.length > 0
            ? `${listNames(here)} ${here.length === 1 ? 'is' : 'are'} here now`
            : isShared
              ? `You and ${listNames(others)} are working on this case`
              : 'Work on this case with someone'
        }
      >
        {here.length > 0 && (
          <span
            className="h-1.5 w-1.5 flex-shrink-0 rounded-full bg-emerald-500"
            data-testid="presence-dot"
          />
        )}
        <svg className="icon-optical h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M17 20h5v-2a4 4 0 00-5.3-3.8M17 20H7m10 0v-2c0-.7-.1-1.3-.4-1.8M7 20H2v-2a4 4 0 015.3-3.8M7 20v-2c0-.7.1-1.3.4-1.8m0 0a5 5 0 019.2 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"
          />
        </svg>
        {isShared && (
          <span className="max-w-[7rem] truncate">
            {others[0]}
            {others.length > 1 ? ` +${others.length - 1}` : ''}
          </span>
        )}
      </button>

      {open && (
        <CasePeopleModal
          caseId={caseId}
          caseName={caseName || 'Untitled case'}
          ownerId={ownerId}
          memberIds={memberIds}
          meId={meId}
          onMembersChanged={next => useGraphStructureStore.getState().setPeople(ownerId, next)}
          onLeft={() => {
            // Nothing here can be saved any more: drop it, don't flush it.
            useGraphStructureStore.getState().closeGraph();
            navigate('/research', { replace: true });
          }}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
};
