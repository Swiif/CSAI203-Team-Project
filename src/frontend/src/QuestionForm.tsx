import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';

export const API = 'http://localhost:5000/api';

export interface Tag { tag_id: number; name: string }
export interface Option { option_text: string; is_correct: boolean }
export interface Question {
  question_id: number;
  question_text: string;
  question_type: 'mcq' | 'true_false';
  points: string | number;
  options: Option[];
  tags?: Tag[];
}

interface Props {
  question?: Question | null;
  onSaved?: () => void;
  onCancel?: () => void;
}

const emptyOptions = (): Option[] => [
  { option_text: '', is_correct: false },
  { option_text: '', is_correct: false }
];

export default function QuestionForm({ question, onSaved, onCancel }: Props) {
  const [questionText, setQuestionText] = useState(question?.question_text ?? '');
  const [questionType, setQuestionType] = useState<'mcq' | 'true_false'>(
    question?.question_type ?? 'mcq'
  );
  const [points, setPoints] = useState(Number(question?.points ?? 1));
  const [options, setOptions] = useState<Option[]>(
    question && question.question_type === 'mcq' ? question.options : emptyOptions()
  );
  const [tfCorrect, setTfCorrect] = useState<0 | 1>(
    question?.question_type === 'true_false' && question.options[1]?.is_correct ? 1 : 0
  );
  const [allTags, setAllTags] = useState<Tag[]>([]);
  const [selectedTags, setSelectedTags] = useState<number[]>(
    question?.tags?.map(t => t.tag_id) ?? []
  );
  const [newTag, setNewTag] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    fetch(`${API}/tags`).then(r => r.json()).then(setAllTags).catch(() => {});
  }, []);

  const updateOption = (i: number, value: string) =>
    setOptions(options.map((o, idx) => (idx === i ? { ...o, option_text: value } : o)));

  const selectCorrect = (i: number) =>
    setOptions(options.map((o, idx) => ({ ...o, is_correct: idx === i })));

  const toggleTag = (id: number) =>
    setSelectedTags(selectedTags.includes(id)
      ? selectedTags.filter(t => t !== id)
      : [...selectedTags, id]);

  const addTag = async () => {
    if (!newTag.trim()) return;
    const res = await fetch(`${API}/tags`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: newTag })
    });
    if (!res.ok) return;
    const tag: Tag = await res.json();
    if (!allTags.some(t => t.tag_id === tag.tag_id)) setAllTags([...allTags, tag]);
    if (!selectedTags.includes(tag.tag_id)) setSelectedTags([...selectedTags, tag.tag_id]);
    setNewTag('');
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');

    const finalOptions: Option[] =
      questionType === 'true_false'
        ? [
            { option_text: 'True', is_correct: tfCorrect === 0 },
            { option_text: 'False', is_correct: tfCorrect === 1 }
          ]
        : options;

    if (!questionText.trim()) return setError('Enter the question text');
    if (points <= 0) return setError('Points must be greater than 0');
    if (
      questionType === 'mcq' &&
      (options.length < 2 ||
        options.some(o => !o.option_text.trim()) ||
        options.filter(o => o.is_correct).length !== 1)
    ) {
      return setError('Add at least two options and select exactly one correct answer');
    }

    const payload = {
      instructor_id: 1, // TODO: take from the logged-in user once login is merged
      question_text: questionText,
      question_type: questionType,
      points,
      options: finalOptions
    };

    try {
      const res = await fetch(
        question ? `${API}/questions/${question.question_id}` : `${API}/questions`,
        {
          method: question ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        }
      );
      const data = await res.json();
      if (!res.ok) return setError(data.message || 'Could not save the question');

      const id = question ? question.question_id : data.question.question_id;

      await fetch(`${API}/tags/question/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tag_ids: selectedTags })
      });

      if (!question) {
        setQuestionText('');
        setPoints(1);
        setOptions(emptyOptions());
        setSelectedTags([]);
      }
      onSaved?.();
    } catch {
      setError('Could not reach the server. Is the backend running?');
    }
  };

  return (
    <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 8, maxWidth: 560 }}>
      <h2>{question ? 'Edit Question' : 'Create Question'}</h2>

      <label>Question</label>
      <textarea value={questionText} onChange={e => setQuestionText(e.target.value)} />

      <label>Question type</label>
      <select
        value={questionType}
        onChange={e => setQuestionType(e.target.value as 'mcq' | 'true_false')}
      >
        <option value="mcq">Multiple Choice</option>
        <option value="true_false">True / False</option>
      </select>

      <label>Points</label>
      <input
        type="number"
        min="1"
        value={points}
        onChange={e => setPoints(Number(e.target.value))}
      />

      <h3>Answer options</h3>
      {questionType === 'mcq' ? (
        <>
          {options.map((o, i) => (
            <div key={i}>
              <input
                value={o.option_text}
                onChange={e => updateOption(i, e.target.value)}
                placeholder={`Option ${i + 1}`}
              />
              <label>
                <input
                  type="radio"
                  name="correct"
                  checked={o.is_correct}
                  onChange={() => selectCorrect(i)}
                />{' '}
                Correct
              </label>
            </div>
          ))}
          <button
            type="button"
            onClick={() => setOptions([...options, { option_text: '', is_correct: false }])}
          >
            Add option
          </button>
        </>
      ) : (
        ['True', 'False'].map((label, i) => (
          <label key={label}>
            <input
              type="radio"
              name="tf"
              checked={tfCorrect === i}
              onChange={() => setTfCorrect(i as 0 | 1)}
            />{' '}
            {label} is correct
          </label>
        ))
      )}

      <h3>Tags (Topic / Difficulty)</h3>
      <div>
        {allTags.map(t => (
          <label key={t.tag_id} style={{ marginRight: 12 }}>
            <input
              type="checkbox"
              checked={selectedTags.includes(t.tag_id)}
              onChange={() => toggleTag(t.tag_id)}
            />{' '}
            {t.name}
          </label>
        ))}
      </div>
      <div>
        <input
          value={newTag}
          onChange={e => setNewTag(e.target.value)}
          placeholder="New tag"
        />
        <button type="button" onClick={addTag}>Add tag</button>
      </div>

      {error && <p style={{ color: 'crimson' }}>{error}</p>}

      <div>
        <button type="submit">Save Question</button>
        {onCancel && <button type="button" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}