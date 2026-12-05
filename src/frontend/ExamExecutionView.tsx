import { useCallback, useEffect, useRef, useState } from 'react';
import { useExamDraft } from '../hooks/useExamDraft';
import { useCountdown } from '../hooks/useCountdown';

/* ---------- API types (match submission.controller.ts) ---------- */

interface ExamQuestion {
  questionId: number;
  questionText: string;
  type: 'MCQ' | 'TF';
  points: number;
  options: string[];
}

interface StartResponse {
  resumed: boolean;
  submission: { submissionId: number; quizId: number };
  quiz: { quizId: number; title: string; durationMinutes: number; totalPoints: number };
  remainingSeconds: number;
  questions: ExamQuestion[];
}

export interface ExamExecutionViewProps {
  quizId: number;
  /** Logged-in student's id (used only for the draft key). */
  userId: number;
  /** JWT sent as "Authorization: Bearer <token>". */
  token: string;
  /** Passcode typed in Eyad's PasscodeModal, if the quiz has one. */
  passcode?: string;
  /** Called after a successful submit (the router shows CompletionPage). */
  onComplete: (submissionId: number) => void;
  /** Called on HTTP 401 (the router redirects to /login). */
  onUnauthorized?: () => void;
}

class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

async function readError(res: Response): Promise<ApiError> {
  let message = `Request failed (${res.status})`;
  try {
    const body = (await res.json()) as { error?: string };
    if (body.error) message = body.error;
  } catch {
    /* body was not JSON */
  }
  return new ApiError(res.status, message);
}

const formatTime = (totalSeconds: number): string => {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
};

/* ---------- Loader: calls POST /api/quizzes/:id/start ---------- */

type LoadState =
  | { phase: 'loading' }
  | { phase: 'error'; message: string }
  | { phase: 'ready'; data: StartResponse };

export default function ExamExecutionView(props: ExamExecutionViewProps) {
  const { quizId, token, passcode, onUnauthorized } = props;
  const [state, setState] = useState<LoadState>({ phase: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState({ phase: 'loading' });

    (async () => {
      try {
        const res = await fetch(`/api/quizzes/${quizId}/start`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
          body: JSON.stringify({ passcode }),
          signal: controller.signal,
        });
        if (res.status === 401) {
          onUnauthorized?.();
          setState({ phase: 'error', message: 'Your session has expired. Please log in again.' });
          return;
        }
        if (!res.ok) throw await readError(res);
        setState({ phase: 'ready', data: (await res.json()) as StartResponse });
      } catch (err) {
        if (controller.signal.aborted) return;
        const message =
          err instanceof ApiError
            ? err.message
            : 'Could not reach the server. Check your connection and try again.';
        setState({ phase: 'error', message });
      }
    })();

    return () => controller.abort();
  }, [quizId, token, passcode, onUnauthorized, attempt]);

  if (state.phase === 'loading') {
    return (
      <div className="exam-root">
        <ExamStyles />
        <p className="exam-status" role="status">Loading your quiz…</p>
      </div>
    );
  }
  if (state.phase === 'error') {
    return (
      <div className="exam-root">
        <ExamStyles />
        <div className="exam-status exam-status--error" role="alert">
          <p>{state.message}</p>
          <button type="button" className="exam-btn" onClick={() => setAttempt((n) => n + 1)}>
            Try again
          </button>
        </div>
      </div>
    );
  }
  return <ExamSession key={state.data.submission.submissionId} data={state.data} {...props} />;
}

/* ---------- The exam itself ---------- */

function ExamSession({ data, userId, token, onComplete, onUnauthorized }: ExamExecutionViewProps & { data: StartResponse }) {
  const { questions, quiz, submission } = data;
  const submissionId = submission.submissionId;

  const { answers, setAnswer, getDraft, clearDraft } = useExamDraft(userId, submissionId);
  const [index, setIndex] = useState(0);
  const [manualSubmitting, setManualSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  /**
   * One shared submit used by the Finish button AND the timer. It reads the
   * draft from localStorage, so a retry after a refresh/offline still works.
   * While one request is running, every caller receives the same promise.
   */
  const inFlight = useRef<Promise<void> | null>(null);
  const submitExam = useCallback((): Promise<void> => {
    if (inFlight.current) return inFlight.current;
    const run = async (): Promise<void> => {
      const draft = getDraft();
      const body = {
        answers: questions.map((q) => ({
          questionId: q.questionId,
          selectedOption: draft[q.questionId] ?? null,
        })),
      };
      const res = await fetch(`/api/submissions/${submissionId}/submit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(body),
      });
      if (res.status === 401) {
        onUnauthorized?.();
        throw new ApiError(401, 'Your session has expired. Please log in again.');
      }
      // 409 = the server already has this submission: treat as success.
      if (!res.ok && res.status !== 409) throw await readError(res);
      clearDraft();
      onComplete(submissionId);
    };
    const promise = run();
    inFlight.current = promise;
    promise.catch(() => {
      if (inFlight.current === promise) inFlight.current = null;
    });
    return promise;
  }, [questions, submissionId, token, getDraft, clearDraft, onComplete, onUnauthorized]);

  const { secondsLeft, isExpired, autoSubmitStatus, retryNow } = useCountdown({
    initialSeconds: data.remainingSeconds,
    onExpire: submitExam,
  });

  const locked = isExpired || manualSubmitting;
  const question = questions[index] as ExamQuestion;
  const answeredCount = questions.filter((q) => answers[q.questionId] !== undefined).length;
  const progressPct = Math.round((answeredCount / questions.length) * 100);

  const handleFinish = async () => {
    const unanswered = questions.length - answeredCount;
    const message =
      unanswered === 0
        ? `You answered all ${questions.length} questions. Submit the quiz now?`
        : `You answered ${answeredCount} of ${questions.length} questions. Unanswered questions score zero. Submit the quiz now?`;
    if (!window.confirm(message)) return;
    setSubmitError(null);
    setManualSubmitting(true);
    try {
      await submitExam();
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err.message
          : 'Could not submit. Your answers are saved on this device. Check your connection and try again.',
      );
      setManualSubmitting(false);
    }
  };

  return (
    <div className="exam-root">
      <ExamStyles />

      <header className="exam-header">
        <div className="exam-header__info">
          <h1 className="exam-title">{quiz.title}</h1>
          <p className="exam-meta">
            {questions.length} questions · {quiz.totalPoints} points · {quiz.durationMinutes} minutes
          </p>
        </div>
        <div
          className={`exam-timer${secondsLeft <= 60 ? ' exam-timer--low' : ''}`}
          role="timer"
          aria-label="Time remaining"
        >
          {formatTime(secondsLeft)}
        </div>
      </header>

      <div className="exam-progress" aria-label={`${answeredCount} of ${questions.length} answered`}>
        <div className="exam-progress__bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progressPct}>
          <div className="exam-progress__fill" style={{ width: `${progressPct}%` }} />
        </div>
        <span className="exam-progress__text">{answeredCount} of {questions.length} answered</span>
      </div>

      {isExpired && (
        <div className="exam-banner" role="alert">
          {autoSubmitStatus === 'waiting-for-connection' ? (
            <>
              <span>Time is up. You are offline or the server is unreachable. Your answers are saved on this device and will be sent when the connection returns.</span>
              <button type="button" className="exam-btn" onClick={() => void retryNow()}>Retry now</button>
            </>
          ) : (
            <span>Time is up. Submitting your answers…</span>
          )}
        </div>
      )}
      {submitError && !isExpired && (
        <div className="exam-banner" role="alert">{submitError}</div>
      )}

      <div className="exam-layout">
        <section className="exam-card" aria-labelledby="exam-question">
          <p className="exam-qmeta">
            Question {index + 1} of {questions.length} · {question.points} {question.points === 1 ? 'point' : 'points'}
          </p>
          <h2 id="exam-question" className="exam-qtext">{question.questionText}</h2>

          <fieldset className="exam-options" disabled={locked}>
            <legend className="exam-sr">Choose one answer</legend>
            {question.options.map((option) => {
              const selected = answers[question.questionId] === option;
              return (
                <label key={option} className={`exam-option${selected ? ' exam-option--selected' : ''}`}>
                  <input
                    type="radio"
                    name={`question-${question.questionId}`}
                    checked={selected}
                    onChange={() => setAnswer(question.questionId, option)}
                  />
                  <span className="exam-option__mark" aria-hidden="true">{selected ? '✓' : ''}</span>
                  <span className="exam-option__text">{option}</span>
                </label>
              );
            })}
          </fieldset>

          <div className="exam-actions">
            <button type="button" className="exam-btn exam-btn--ghost" onClick={() => setIndex((i) => i - 1)} disabled={index === 0}>
              Previous
            </button>
            <button type="button" className="exam-btn" onClick={() => setIndex((i) => i + 1)} disabled={index === questions.length - 1}>
              Next
            </button>
          </div>
        </section>

        <nav className="exam-nav" aria-label="Question navigator">
          <p className="exam-nav__title">Questions</p>
          <div className="exam-nav__grid">
            {questions.map((q, i) => {
              const answered = answers[q.questionId] !== undefined;
              const classes = ['exam-nav__btn'];
              if (answered) classes.push('exam-nav__btn--answered');
              if (i === index) classes.push('exam-nav__btn--current');
              return (
                <button
                  key={q.questionId}
                  type="button"
                  className={classes.join(' ')}
                  aria-current={i === index ? 'true' : undefined}
                  aria-label={`Question ${i + 1}${answered ? ', answered' : ', not answered'}`}
                  onClick={() => setIndex(i)}
                >
                  {i + 1}
                </button>
              );
            })}
          </div>
          <p className="exam-nav__legend">Filled = answered</p>
          <p className="exam-saved" role="status">Draft saved locally</p>
          <button type="button" className="exam-btn exam-btn--finish exam-nav__finish" onClick={() => void handleFinish()} disabled={locked}>
            {manualSubmitting ? 'Submitting…' : 'Finish Quiz'}
          </button>
        </nav>
      </div>
    </div>
  );
}

/* ---------- Styles (scoped by the exam- prefix; responsive 360px–1920px) ---------- */

function ExamStyles() {
  return (
    <style>{`
      .exam-root { --ink:#1b2330; --muted:#4a5565; --line:#d5dce4; --paper:#f5f7f9; --card:#fff;
        --accent:#0f5c6e; --accent-tint:#e1f0f3; --warn:#b3261e;
        min-height:100vh; box-sizing:border-box; padding:16px; background:var(--paper); color:var(--ink);
        font-family:'Segoe UI',system-ui,-apple-system,sans-serif; }
      .exam-root *, .exam-root *::before, .exam-root *::after { box-sizing:border-box; }
      .exam-status { max-width:480px; margin:15vh auto; text-align:center; font-size:18px; }
      .exam-status--error { color:var(--warn); }
      .exam-header { max-width:1000px; margin:0 auto 12px; display:flex; gap:16px; align-items:center; justify-content:space-between; flex-wrap:wrap; }
      .exam-header__info { min-width:0; flex:1 1 240px; }
      .exam-title { margin:0; font-size:24px; overflow-wrap:anywhere; }
      .exam-meta { margin:4px 0 0; color:var(--muted); font-size:14px; }
      .exam-timer { font-variant-numeric:tabular-nums; font-size:36px; font-weight:700; letter-spacing:.02em;
        padding:6px 18px; border-radius:10px; background:var(--ink); color:#fff; }
      .exam-timer--low { background:var(--warn); }
      .exam-progress { max-width:1000px; margin:0 auto 16px; display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
      .exam-progress__bar { flex:1 1 200px; height:10px; border-radius:5px; background:var(--line); overflow:hidden; }
      .exam-progress__fill { height:100%; background:var(--accent); transition:width .2s; }
      .exam-progress__text { font-size:14px; color:var(--muted); }
      .exam-banner { max-width:1000px; margin:0 auto 16px; padding:12px 16px; border-radius:8px; border:1px solid var(--warn);
        background:#fdeceb; color:var(--warn); display:flex; gap:12px; align-items:center; justify-content:space-between; flex-wrap:wrap; }
      .exam-layout { max-width:1000px; margin:0 auto; display:grid; grid-template-columns:minmax(0,1fr) 240px; gap:16px; align-items:start; }
      .exam-card, .exam-nav { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:20px; }
      .exam-qmeta { margin:0 0 8px; color:var(--muted); font-size:14px; }
      .exam-qtext { margin:0 0 20px; font-size:22px; line-height:1.35; overflow-wrap:anywhere; }
      .exam-options { border:0; margin:0; padding:0; display:grid; gap:10px; min-width:0; }
      .exam-option { display:flex; align-items:center; gap:12px; padding:12px 14px; border:2px solid var(--line); border-radius:10px; cursor:pointer; background:#fff; }
      .exam-option:hover { border-color:var(--accent); }
      .exam-option--selected { border-color:var(--accent); background:var(--accent-tint); font-weight:600; }
      .exam-option input { position:absolute; opacity:0; pointer-events:none; }
      .exam-option:focus-within { outline:3px solid var(--accent); outline-offset:2px; }
      .exam-option__mark { flex:none; width:24px; height:24px; border-radius:50%; border:2px solid var(--muted); color:#fff; font-size:14px; line-height:20px; text-align:center; }
      .exam-option--selected .exam-option__mark { background:var(--accent); border-color:var(--accent); }
      .exam-option__text { min-width:0; overflow-wrap:anywhere; }
      .exam-options:disabled .exam-option { cursor:not-allowed; opacity:.7; }
      .exam-actions { margin-top:24px; display:flex; justify-content:space-between; gap:12px; }
      .exam-btn { padding:10px 20px; font-size:16px; border-radius:8px; border:2px solid var(--accent); background:var(--accent); color:#fff; cursor:pointer; }
      .exam-btn--ghost { background:#fff; color:var(--accent); }
      .exam-btn--finish { background:var(--ink); border-color:var(--ink); }
      .exam-btn:disabled { opacity:.45; cursor:not-allowed; }
      .exam-btn:focus-visible, .exam-nav__btn:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }
      .exam-nav__title { margin:0 0 10px; font-weight:600; }
      .exam-nav__grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(40px,1fr)); gap:8px; }
      .exam-nav__btn { height:40px; border-radius:8px; border:2px solid var(--line); background:#fff; color:var(--ink); font-size:15px; cursor:pointer; }
      .exam-nav__btn--answered { background:var(--accent); border-color:var(--accent); color:#fff; }
      .exam-nav__btn--current { box-shadow:0 0 0 3px var(--ink); }
      .exam-nav__legend { margin:10px 0 0; font-size:13px; color:var(--muted); }
      .exam-saved { margin:12px 0 0; font-size:13px; color:var(--accent); }
      .exam-nav__finish { width:100%; margin-top:16px; }
      .exam-sr { position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); }
      @media (max-width:760px) {
        .exam-layout { grid-template-columns:minmax(0,1fr); }
        .exam-nav { order:-1; }
        .exam-timer { font-size:28px; }
        .exam-qtext { font-size:19px; }
      }
      @media (prefers-reduced-motion:reduce) { .exam-progress__fill { transition:none; } }
    `}</style>
  );
}
