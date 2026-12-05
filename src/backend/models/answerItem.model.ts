import type { Queryable } from './submission.model';
import type { GradedItem } from './grading.service';

export interface AnswerItem {
  answerItemId: number;
  submissionId: number;
  questionId: number;
  selectedOption: string | null;
  marksAwarded: number;
}

const COLUMNS = `answer_item_id AS "answerItemId", submission_id AS "submissionId",
  question_id AS "questionId", selected_option AS "selectedOption",
  marks_awarded AS "marksAwarded"`;

/**
 * Saves one answer. If the student already has an answer item for this
 * question in this submission, it is updated (UNIQUE(submission_id, question_id)).
 */
export async function upsertAnswerItem(
  db: Queryable,
  submissionId: number,
  item: Pick<GradedItem, 'questionId' | 'selectedOption' | 'marksAwarded'>,
): Promise<AnswerItem> {
  const result = await db.query<AnswerItem>(
    `INSERT INTO answer_items (submission_id, question_id, selected_option, marks_awarded)
     VALUES ($1, $2, $3, $4)
     ON CONFLICT (submission_id, question_id)
     DO UPDATE SET selected_option = EXCLUDED.selected_option,
                   marks_awarded   = EXCLUDED.marks_awarded
     RETURNING ${COLUMNS}`,
    [submissionId, item.questionId, item.selectedOption, item.marksAwarded],
  );
  return result.rows[0] as AnswerItem;
}

/** Saves all graded items of a submission (call inside the submit transaction). */
export async function saveAnswerItems(
  db: Queryable,
  submissionId: number,
  items: readonly GradedItem[],
): Promise<void> {
  for (const item of items) {
    await upsertAnswerItem(db, submissionId, item);
  }
}

export async function getAnswerItemsBySubmission(
  db: Queryable,
  submissionId: number,
): Promise<AnswerItem[]> {
  const result = await db.query<AnswerItem>(
    `SELECT ${COLUMNS} FROM answer_items WHERE submission_id = $1 ORDER BY question_id`,
    [submissionId],
  );
  return result.rows;
}
