import { calculateTotal, gradeSubmission } from '../../src/models/grading.service';
import type { GradableQuestion } from '../../src/models/grading.service';

const questions: GradableQuestion[] = [
  { questionId: 1, type: 'MCQ', points: 2, correctAnswer: 'Paris' },
  { questionId: 2, type: 'TF', points: 3, correctAnswer: 'True' },
  { questionId: 3, type: 'MCQ', points: 5, correctAnswer: '4' },
];

describe('GradingService', () => {
  it('awards full points when all answers are correct', () => {
    const items = gradeSubmission(questions, [
      { questionId: 1, selectedOption: 'Paris' },
      { questionId: 2, selectedOption: 'True' },
      { questionId: 3, selectedOption: '4' },
    ]);
    expect(items.every((i) => i.isCorrect)).toBe(true);
    expect(calculateTotal(items)).toBe(10);
  });

  it('awards zero when all answers are incorrect', () => {
    const items = gradeSubmission(questions, [
      { questionId: 1, selectedOption: 'Rome' },
      { questionId: 2, selectedOption: 'False' },
      { questionId: 3, selectedOption: '5' },
    ]);
    expect(items.every((i) => !i.isCorrect && i.marksAwarded === 0)).toBe(true);
    expect(calculateTotal(items)).toBe(0);
  });

  it('gives zero to unanswered questions and still returns an item for each', () => {
    const items = gradeSubmission(questions, []);
    expect(items).toHaveLength(3);
    expect(items.every((i) => i.selectedOption === null && i.marksAwarded === 0)).toBe(true);
    expect(calculateTotal(items)).toBe(0);
  });

  it('treats null and blank selections as unanswered', () => {
    const items = gradeSubmission(questions, [
      { questionId: 1, selectedOption: null },
      { questionId: 2, selectedOption: '   ' },
    ]);
    expect(items.map((i) => i.selectedOption)).toEqual([null, null, null]);
  });

  it('adds only the points of the correct questions in a mixed submission', () => {
    const items = gradeSubmission(questions, [
      { questionId: 1, selectedOption: 'Paris' },
      { questionId: 2, selectedOption: 'False' },
    ]);
    expect(calculateTotal(items)).toBe(2);
  });

  it('ignores case and surrounding spaces, and answers for unknown questions', () => {
    const items = gradeSubmission(questions, [
      { questionId: 2, selectedOption: ' true ' },
      { questionId: 99, selectedOption: 'x' },
    ]);
    expect(items).toHaveLength(3);
    expect(calculateTotal(items)).toBe(3);
  });
});
