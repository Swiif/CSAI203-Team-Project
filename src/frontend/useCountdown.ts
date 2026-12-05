import { useCallback, useEffect, useRef, useState } from 'react';

export type AutoSubmitStatus = 'idle' | 'submitting' | 'waiting-for-connection' | 'done';

interface Options {
  /** remainingSeconds computed by the SERVER (start response). */
  initialSeconds: number;
  /**
   * Submits the exam (using the locally stored draft). Must resolve when the
   * submission succeeded and reject when it failed (e.g. network down).
   */
  onExpire: () => Promise<void>;
}

/**
 * Countdown that auto-submits at 00:00 (FR15 / UC15).
 *
 * - The starting value comes from the server. The browser's wall clock is
 *   never used to decide the official time: ticks are measured with the
 *   monotonic performance.now() from the moment the server value arrived.
 * - The auto-submit runs once; an in-flight/done guard prevents duplicates.
 * - If it fails (offline), it is retried when the browser fires "online".
 * - The interval and the listener are removed on unmount.
 */
export function useCountdown({ initialSeconds, onExpire }: Options) {
  const [secondsLeft, setSecondsLeft] = useState(() => Math.max(0, Math.ceil(initialSeconds)));
  const [status, setStatus] = useState<AutoSubmitStatus>('idle');

  const onExpireRef = useRef(onExpire);
  useEffect(() => {
    onExpireRef.current = onExpire;
  });

  const mountedRef = useRef(true);
  const expiredRef = useRef(false);
  const inFlightRef = useRef(false);
  const doneRef = useRef(false);

  const attemptSubmit = useCallback(async (): Promise<void> => {
    if (doneRef.current || inFlightRef.current) return;
    inFlightRef.current = true;
    if (mountedRef.current) setStatus('submitting');
    try {
      await onExpireRef.current();
      doneRef.current = true;
      if (mountedRef.current) setStatus('done');
    } catch {
      if (mountedRef.current) setStatus('waiting-for-connection');
    } finally {
      inFlightRef.current = false;
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    const deadline = performance.now() + Math.max(0, initialSeconds) * 1000;

    const tick = () => {
      const left = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
      setSecondsLeft(left);
      if (left === 0 && !expiredRef.current) {
        expiredRef.current = true;
        void attemptSubmit();
      }
    };
    tick();
    const intervalId = window.setInterval(tick, 250);

    const handleOnline = () => {
      if (expiredRef.current) void attemptSubmit();
    };
    window.addEventListener('online', handleOnline);

    return () => {
      mountedRef.current = false;
      window.clearInterval(intervalId);
      window.removeEventListener('online', handleOnline);
    };
  }, [initialSeconds, attemptSubmit]);

  return {
    secondsLeft,
    isExpired: secondsLeft === 0,
    autoSubmitStatus: status,
    /** Manual retry for the "waiting for connection" state. */
    retryNow: attemptSubmit,
  };
}
