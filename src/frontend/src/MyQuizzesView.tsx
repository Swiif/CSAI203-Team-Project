// Owner: Ahmed (FR10). Instructor's quizzes with a Draft / Published filter and a publish toggle.
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { quizApi } from '../api/quizApi';

type Filter = 'all' | 'draft' | 'published';

export default function MyQuizzesView() {
  const [quizzes, setQuizzes] = useState<any[]>([]);
  const [filter, setFilter] = useState<Filter>('all');
  const [error, setError] = useState('');

  const load = () =>
    quizApi.mine(filter === 'all' ? undefined : filter === 'published').then(setQuizzes).catch(e => setError(e.message));

  useEffect(() => { load(); }, [filter]); // eslint-disable-line

  async function toggle(q: any) {
    setError('');
    try { await quizApi.setPublished(q.id, !q.is_published); await load(); }
    catch (e: any) { setError(e.message); }
  }

  return (
    <main style={{ maxWidth: 820, margin: '0 auto', padding: 16 }}>
      <h1>My quizzes</h1>
      <div role="group" aria-label="Filter">
        {(['all', 'draft', 'published'] as Filter[]).map(f => (
          <button key={f} aria-pressed={filter === f} onClick={() => setFilter(f)}>{f[0].toUpperCase() + f.slice(1)}</button>
        ))}
        <Link to="/quizzes/new" style={{ marginLeft: 12 }}>New quiz</Link>
      </div>
      {error && <p role="alert" style={{ color: '#b00020' }}>{error}</p>}
      {quizzes.length === 0 ? <p>No quizzes here yet. Create one to get started.</p> : (
        <table>
          <thead><tr><th>Title</th><th>Questions</th><th>Points</th><th>Status</th><th></th></tr></thead>
          <tbody>{quizzes.map(q => (
            <tr key={q.id}>
              <td><Link to={`/quizzes/${q.id}/edit`}>{q.title}</Link></td>
              <td>{q.question_count}</td><td>{q.total_points}</td>
              <td>{q.is_published ? 'Published' : 'Draft'}</td>
              <td><button onClick={() => toggle(q)}>{q.is_published ? 'Unpublish' : 'Publish'}</button></td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </main>
  );
}
