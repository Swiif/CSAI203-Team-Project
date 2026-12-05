// Owner: Ahmed (FR6, FR7, FR10). Section 1 = details, section 2 = attach from bank, with live total points.
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { quizApi } from '../api/quizApi';
import { AccessSettingsPanel } from '../components/AccessSettingsPanel'; // Eyad's panel (props: { quizId: number })

type Q = { id: number; text: string; type: string; points: number };

export default function QuizBuilderView() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [quizId, setQuizId] = useState<number | null>(id ? Number(id) : null);
  const [form, setForm] = useState({ title: '', description: '', duration_minutes: 30 });
  const [attached, setAttached] = useState<Q[]>([]);
  const [bank, setBank] = useState<Q[]>([]);
  const [picked, setPicked] = useState<number[]>([]);
  const [totalPoints, setTotalPoints] = useState(0);
  const [published, setPublished] = useState(false);
  const [msg, setMsg] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);

  const say = (kind: 'ok' | 'error', text: string) => setMsg({ kind, text });

  async function load(qid: number) {
    const q = await quizApi.get(qid);
    setForm({ title: q.title, description: q.description ?? '', duration_minutes: q.duration_minutes });
    setAttached(q.questions); setTotalPoints(q.totalPoints); setPublished(q.is_published);
  }

  useEffect(() => {
    quizApi.bankQuestions().then(setBank).catch(e => say('error', e.message));
    if (quizId) load(quizId).catch(e => say('error', e.message));
  }, []); // eslint-disable-line

  async function saveDraft() {
    try {
      if (quizId) { await quizApi.update(quizId, form); say('ok', 'Draft saved'); }
      else {
        const q = await quizApi.create(form);
        setQuizId(q.id); navigate(`/quizzes/${q.id}/edit`, { replace: true }); say('ok', 'Draft saved');
      }
    } catch (e: any) { say('error', e.message); }
  }

  async function attachPicked() {
    if (!quizId) return say('error', 'Save the draft first, then add questions');
    try {
      const r = await quizApi.attach(quizId, picked);
      setPicked([]); await load(quizId); setTotalPoints(r.totalPoints); say('ok', `${r.added} question(s) added`);
    } catch (e: any) { say('error', e.message); }
  }

  async function detach(qid: number) {
    if (!quizId) return;
    try { const r = await quizApi.detach(quizId, qid); setAttached(a => a.filter(x => x.id !== qid)); setTotalPoints(r.totalPoints); }
    catch (e: any) { say('error', e.message); }
  }

  async function togglePublish() {
    if (!quizId) return say('error', 'Save the draft first');
    try { const q = await quizApi.setPublished(quizId, !published); setPublished(q.is_published); say('ok', q.is_published ? 'Published' : 'Unpublished'); }
    catch (e: any) { say('error', e.message); }
  }

  const attachedIds = new Set(attached.map(q => q.id));
  const available = bank.filter(q => !attachedIds.has(q.id));

  return (
    <main style={{ maxWidth: 820, margin: '0 auto', padding: 16 }}>
      <h1>{quizId ? 'Edit quiz' : 'New quiz'}</h1>
      {msg && <p role="alert" style={{ color: msg.kind === 'error' ? '#b00020' : '#1b6e3c' }}>{msg.text}</p>}

      <section>
        <h2>Quiz details</h2>
        <label>Title<br /><input value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} /></label><br />
        <label>Description<br /><textarea value={form.description} onChange={e => setForm({ ...form, description: e.target.value })} /></label><br />
        <label>Duration (minutes)<br />
          <input type="number" min={1} value={form.duration_minutes}
                 onChange={e => setForm({ ...form, duration_minutes: Number(e.target.value) })} />
        </label>
      </section>

      <section>
        <h2>Questions <small>Total points: {totalPoints}</small></h2>
        {attached.length === 0 ? <p>No questions yet. Pick some from the bank below.</p> : (
          <ul>{attached.map(q => (
            <li key={q.id}>{q.text} ({q.points} pts) <button onClick={() => detach(q.id)}>Remove</button></li>
          ))}</ul>
        )}
        <h3>Question bank</h3>
        {available.length === 0 ? <p>No more questions to add.</p> : (
          <ul style={{ listStyle: 'none', padding: 0 }}>{available.map(q => (
            <li key={q.id}><label>
              <input type="checkbox" checked={picked.includes(q.id)}
                     onChange={e => setPicked(p => e.target.checked ? [...p, q.id] : p.filter(x => x !== q.id))} />
              {' '}{q.text} ({q.type}, {q.points} pts)
            </label></li>
          ))}</ul>
        )}
        <button disabled={picked.length === 0} onClick={attachPicked}>Add selected questions</button>
      </section>

      {quizId && <section><h2>Access settings</h2><AccessSettingsPanel quizId={quizId} /></section>}

      <div style={{ display: 'flex', gap: 8, marginTop: 16 }}>
        <button onClick={saveDraft}>Save draft</button>
        <button onClick={togglePublish}>{published ? 'Unpublish' : 'Publish'}</button>
      </div>
    </main>
  );
}
