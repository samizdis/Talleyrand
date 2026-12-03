/**
 * Who is signed in, for code that runs outside React (the stores).
 *
 * On a case several people work in, a question records who asked it and a
 * read records who read it; both need the current person's identity — the
 * same one the server stores cases under. AuthContext keeps this in step with
 * the session.
 */
let currentUserId: string | null = null;

export function setCurrentUserId(userId: string | null): void {
  currentUserId = userId;
}

export function getCurrentUserId(): string | null {
  return currentUserId;
}
