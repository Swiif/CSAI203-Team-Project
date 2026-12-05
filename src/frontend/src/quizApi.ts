// Owner: Ahmed. Thin fetch wrapper for the quiz endpoints. Token key must match Eyad's LoginView.
const token = () => localStorage.getItem('token') ?? '';

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token()}`, ...(init.headers ?? {}) },
  });
  if (res.status === 401) { window.location.href = '/login'; throw new Error('Session expired'); }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error ?? `Request failed (${res.status})`);
  return body as T;
}

export const quizApi = {
  mine:       (published?: boolean) => call<any[]>(`/api/quizzes/mine${published === undefined ? '' : `?published=${published}`}`),
  get:        (id: number)          => call<any>(`/api/quizzes/${id}`),
  create:     (d: object)           => call<any>('/api/quizzes', { method: 'POST', body: JSON.stringify(d) }),
  update:     (id: number, d: object) => call<any>(`/api/quizzes/${id}`, { method: 'PUT', body: JSON.stringify(d) }),
  attach:     (id: number, questionIds: number[]) =>
                call<{ added: number; totalPoints: number }>(`/api/quizzes/${id}/questions`, { method: 'POST', body: JSON.stringify({ questionIds }) }),
  detach:     (id: number, qid: number) => call<{ totalPoints: number }>(`/api/quizzes/${id}/questions/${qid}`, { method: 'DELETE' }),
  setPublished: (id: number, published: boolean) =>
                call<any>(`/api/quizzes/${id}/publish`, { method: 'PATCH', body: JSON.stringify({ published }) }),
  bankQuestions: () => call<any[]>('/api/questions'), // Salma's endpoint
};
