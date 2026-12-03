import type { Person } from '../types';

// Password accounts are stored under an address made up from the username
// (see the backend's auth_password); nobody should have to read it.
const ACCOUNT_SUFFIX = '@talleyrand.internal';

/** What to call someone, given the identity cases are stored under. */
export function displayName(personId: string, people: Person[] = []): string {
  const known = people.find(person => person.id === personId);
  if (known) return known.name;
  return personId.endsWith(ACCOUNT_SUFFIX) ? personId.slice(0, -ACCOUNT_SUFFIX.length) : personId;
}

/** "aaron", "aaron and kim", "aaron, kim and lee". */
export function listNames(names: string[]): string {
  if (names.length <= 1) return names.join('');
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}
