/**
 * Grading engine (FR13 / UC13). Pure functions: no database, no HTTP.
 * Supports MCQ and True/False only. A correct answer earns the question's
 * points; a wrong or unanswered question earns zero.
 */

export type QuestionType = 'MCQ' | 'TF';

export interface GradableQuestion {
  questionId: number;
  type: QuestionType;
  points: number;
  correctAnswer: string;
}

export interface SubmittedAnswer {
  questionId: number;
  selectedOption: string | null;
}

export interface GradedItem {
  questionId: number;
  selectedOption: string | null;
  isCorrect: boolean;
  marksAwarded: number;
}

const normalize = (value: string): string => value.trim().toLowerCase();

/**
 * Grades every question of the quiz (not only the answered ones), so an
 * unanswered question produces an item with selectedOption = null and 0 marks.
 * Answers for question ids that are not in `questions` are ignored.
 */
export function gradeSubmission(
  questions: readonly GradableQuestion[],
  answers: readonly SubmittedAnswer[],
): GradedItem[] {
  const selectedByQuestion = new Map<number, string | null>();
  for (const answer of answers) {
    selectedByQuestion.set(answer.questionId, answer.selectedOption);
  }

  return questions.map((question): GradedItem => {
    const raw = selectedByQuestion.get(question.questionId) ?? null;
    const selectedOption = raw !== null && raw.trim() !== '' ? raw : null;
    const isCorrect =
      selectedOption !== null &&
      normalize(selectedOption) === normalize(question.correctAnswer);
    return {
      questionId: question.questionId,
      selectedOption,
      isCorrect,
      marksAwarded: isCorrect ? question.points : 0,
    };
  });
}

/** Sum of marks awarded over all graded items. */
export function calculateTotal(items: readonly GradedItem[]): number {
  return items.reduce((sum, item) => sum + item.marksAwarded, 0);
}
