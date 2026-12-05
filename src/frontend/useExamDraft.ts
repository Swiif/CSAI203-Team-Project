import { useCallback, useRef, useState } from 'react';

/** questionId -> the option text the student selected. */
export type DraftAnswers = Record<number, string>;

export const draftKey = (userId: number, submissionId: number): string =>
  `quizapp:draft:${userId}:${submissionId}`;

/** Returns null when nothing usable is stored (or storage is unavailable). */
function readStoredDraft(key: string): DraftAnswers | null {
  try {
    const raw = window.localStorage.getItem(key);
    if (raw === null) return null;
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) return null;
    const draft: DraftAnswers = {};
    for (const [questionId, value] of Object.entries(parsed)) {
      if (typeof value === 'string') draft[Number(questionId)] = value;
    }
    return draft;
  } catch {
    return null;
  }
}

function writeStoredDraft(key: string, draft: DraftAnswers): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(draft));
  } catch {
    /* storage full or blocked: the in-memory answers still work */
  }
}

/**
 * Keeps the student's answers in React state AND in localStorage.
 * - every change is written immediately,
 * - a page refresh restores them,
 * - clearDraft() removes them after a successful submission.
 * Mount it only once userId and submissionId are known (use a `key` prop on
 * the parent component so a different attempt starts with a fresh hook).
 */
export function useExamDraft(userId: number, submissionId: number) {
  const key = draftKey(userId, submissionId);
  const [answers, setAnswers] = useState<DraftAnswers>(() => readStoredDraft(key) ?? {});
  const latest = useRef<DraftAnswers>(answers);

  const setAnswer = useCallback(
    (questionId: number, selectedOption: string) => {
      const next = { ...latest.current, [questionId]: selectedOption };
      latest.current = next;
      writeStoredDraft(key, next);
      setAnswers(next);
    },
    [key],
  );

  /** Freshest copy of the draft, read from storage (falls back to memory). */
  const getDraft = useCallback((): DraftAnswers => readStoredDraft(key) ?? latest.current, [key]);

  const clearDraft = useCallback(() => {
    try {
      window.localStorage.removeItem(key);
    } catch {
      /* ignore */
    }
  }, [key]);

  return { answers, setAnswer, getDraft, clearDraft };
}
