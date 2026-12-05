import { useCallback, useEffect, useState } from 'react';
import QuestionForm, { API } from "./QuestionForm";
import type { Question, Tag } from './QuestionForm';
export default function QuestionBankView() {
  const [questions, setQuestions] = useState<Question[]>([]);
  const [tags, setTags] = useState<Tag[]>([]);
  const [keyword, setKeyword] = useState('');
  const [tagId, setTagId] = useState('');
  const [type, setType] = useState('');
  const [message, setMessage] = useState('');
  const [editing, setEditing] = useState<Question | null>(null);
  const [showForm, setShowForm] = useState(false);

  const load = useCallback(async () => {
    const params = new URLSearchParams();
    if (keyword) params.set('keyword', keyword);
    if (tagId) params.set('tag_id', tagId);
    if (type) params.set('question_type', type);
    try {
      const res = await fetch(`${API}/questions?${params.toString()}`);
      setQuestions(await res.json());
    } catch {
      setMessage('Could not load questions. Is the backend running?');
    }
  }, [keyword, tagId, type]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    fetch(`${API}/tags`).then(r => r.json()).then(setTags).catch(() => {});
  }, [showForm]);

  const remove = async (q: Question) => {
    if (!window.confirm('Delete this question?')) return;
    const res = await fetch(`${API}/questions/${q.question_id}`, { method: 'DELETE' });
    const data = await res.json();
    if (res.status === 409) {
      setMessage(`Warning: ${data.message}. Remove it from the quiz first.`);
      return;
    }
    setMessage(res.ok ? 'Question deleted.' : data.message || 'Delete failed');
    load();
  };

  if (showForm || editing) {
    return (
      <QuestionForm
        question={editing}
        onSaved={() => { setShowForm(false); setEditing(null); setMessage('Question saved.'); load(); }}
        onCancel={() => { setShowForm(false); setEditing(null); }}
      />
    );
  }

  return (
    <div>
      <h2>Question Bank</h2>

      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        <input
          placeholder="Search questions..."
          value={keyword}
          onChange={e => setKeyword(e.target.value)}
        />
        <select value={tagId} onChange={e => setTagId(e.target.value)}>
          <option value="">All tags</option>
          {tags.map(t => <option key={t.tag_id} value={t.tag_id}>{t.name}</option>)}
        </select>
        <select value={type} onChange={e => setType(e.target.value)}>
          <option value="">All types</option>
          <option value="mcq">Multiple Choice</option>
          <option value="true_false">True / False</option>
        </select>
        <button onClick={() => setShowForm(true)}>+ New question</button>
      </div>

      {message && <p>{message}</p>}

      <table border={1} cellPadding={6} style={{ borderCollapse: 'collapse', width: '100%' }}>
        <thead>
          <tr>
            <th>Question</th><th>Type</th><th>Points</th><th>Tags</th><th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {questions.length === 0 && (
            <tr><td colSpan={5}>No questions found.</td></tr>
          )}
          {questions.map(q => (
            <tr key={q.question_id}>
              <td>{q.question_text}</td>
              <td>{q.question_type === 'mcq' ? 'MCQ' : 'True/False'}</td>
              <td>{q.points}</td>
              <td>{q.tags?.map(t => t.name).join(', ')}</td>
              <td>
                <button onClick={() => setEditing(q)}>Edit</button>
                <button onClick={() => remove(q)}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}