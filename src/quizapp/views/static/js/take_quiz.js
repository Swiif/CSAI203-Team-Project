/* Quiz-taking page: question navigator, progress, countdown, review screen,
 * auto-submit (FR11/FR12/FR15) and network-drop protection (NFR4).
 *
 * The server owns the clock: the countdown starts from the remaining seconds
 * the server computed. Answers are saved to localStorage AND to the server;
 * failed saves are retried every 2 seconds and when the browser goes online.
 */
(function () {
  "use strict";

  const configElement = document.getElementById("exam-config");
  if (!configElement) {
    return;
  }
  const config = JSON.parse(configElement.textContent);
  const RETRY_MS = 2000;
  const draftKey = "quizapp:draft:" + config.user_id + ":" + config.attempt_id;

  const form = document.getElementById("exam-form");
  const sections = Array.from(document.querySelectorAll(".exam-question"));
  const navButtons = Array.from(document.querySelectorAll("[data-goto]"));
  const questionIds = sections.map(function (section) { return section.dataset.qid; });
  const els = {
    main: document.getElementById("exam-main"),
    review: document.getElementById("exam-review"),
    reviewText: document.getElementById("exam-review-text"),
    reviewWarning: document.getElementById("exam-review-warning"),
    progressText: document.getElementById("exam-progress-text"),
    progress: document.getElementById("exam-progress"),
    sync: document.getElementById("exam-sync"),
    message: document.getElementById("exam-message"),
    timer: document.getElementById("exam-timer"),
    auto: document.getElementById("exam-auto"),
    prev: document.getElementById("exam-prev"),
    next: document.getElementById("exam-next"),
    finish: document.getElementById("exam-finish"),
    confirm: document.getElementById("exam-confirm"),
    back: document.getElementById("exam-return")
  };

  let current = 0;
  let locked = false;
  let hadFailure = false;
  let flushing = false;
  let submitRequested = false;
  let submitting = false;
  let autoFlag = false;

  /* ---------- draft in localStorage: {answers: {qid: text}, pending: {qid: text}} ---------- */
  function loadDraft() {
    try {
      const parsed = JSON.parse(window.localStorage.getItem(draftKey));
      if (parsed && typeof parsed.answers === "object" && typeof parsed.pending === "object") {
        return { answers: parsed.answers || {}, pending: parsed.pending || {} };
      }
    } catch (error) { /* no usable draft */ }
    return { answers: {}, pending: {} };
  }

  function persistDraft() {
    try {
      window.localStorage.setItem(draftKey, JSON.stringify(draft));
    } catch (error) { /* storage blocked: the server copy still works */ }
  }

  function clearDraft() {
    try {
      window.localStorage.removeItem(draftKey);
    } catch (error) { /* ignore */ }
  }

  const draft = loadDraft();

  /* ---------- restore after reload ---------- */
  function radiosFor(qid) {
    return Array.from(form.querySelectorAll('input[type="radio"][name="q_' + qid + '"]'));
  }

  function restore() {
    Object.keys(config.saved_answers || {}).forEach(function (qid) {
      if (draft.answers[qid] === undefined) {
        draft.answers[qid] = config.saved_answers[qid];
      }
    });
    questionIds.forEach(function (qid) {
      const value = draft.answers[qid];
      if (value === undefined) {
        return;
      }
      radiosFor(qid).forEach(function (radio) { radio.checked = radio.value === value; });
      if (config.saved_answers[qid] !== value) {
        draft.pending[qid] = value; // chosen offline earlier: still has to reach the server
      }
    });
    persistDraft();
  }

  /* ---------- UI ---------- */
  function setStatus(text) {
    els.sync.textContent = text;
  }

  function showMessage(text) {
    els.message.textContent = text;
    els.message.classList.toggle("exam-hidden", !text);
  }

  function answeredCount() {
    return questionIds.filter(function (qid) { return draft.answers[qid] !== undefined; }).length;
  }

  function updateProgress() {
    const total = questionIds.length;
    const answered = answeredCount();
    els.progressText.textContent = "Answered " + answered + " of " + total;
    els.progress.value = answered;
    navButtons.forEach(function (button, index) {
      button.classList.toggle("is-answered", draft.answers[questionIds[index]] !== undefined);
      button.classList.toggle("is-current", index === current);
      button.setAttribute("aria-current", index === current ? "true" : "false");
    });
  }

  function showQuestion(index) {
    current = Math.max(0, Math.min(sections.length - 1, index));
    sections.forEach(function (section, i) { section.classList.toggle("exam-hidden", i !== current); });
    els.prev.disabled = current === 0;
    els.next.disabled = current === sections.length - 1;
    updateProgress();
  }

  function lockInputs() {
    locked = true;
    form.querySelectorAll("input, button").forEach(function (control) { control.disabled = true; });
  }

  function openReview() {
    const total = questionIds.length;
    const answered = answeredCount();
    els.reviewText.textContent = "Answered " + answered + " of " + total;
    els.reviewWarning.classList.toggle("exam-hidden", answered === total);
    els.main.classList.add("exam-hidden");
    els.review.classList.remove("exam-hidden");
  }

  function closeReview() {
    els.review.classList.add("exam-hidden");
    els.main.classList.remove("exam-hidden");
  }

  /* ---------- NFR4: save each answer to the server, retry on failure ---------- */
  function sendOne(qid) {
    const value = draft.pending[qid];
    return window.fetch(config.save_url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_id: Number(qid), answer: value })
    }).then(function (response) {
      if (response.status >= 500) {
        throw new Error("server error");
      }
      // 2xx saved; 4xx = the server refuses it (e.g. time is up): do not retry forever.
      if (draft.pending[qid] === value) {
        delete draft.pending[qid];
        persistDraft();
      }
    });
  }

  function flushPending() {
    const ids = Object.keys(draft.pending);
    if (flushing || ids.length === 0) {
      return;
    }
    flushing = true;
    ids.reduce(function (chain, qid) {
      return chain.then(function () { return sendOne(qid); });
    }, Promise.resolve()).then(function () {
      flushing = false;
      if (Object.keys(draft.pending).length > 0) {
        flushPending();
        return;
      }
      setStatus(hadFailure ? "Synced" : "Saved");
      hadFailure = false;
    }, function () {
      flushing = false;
      hadFailure = true;
      setStatus("Offline - retrying");
    });
  }

  function syncNow() {
    if (submitRequested) {
      doSubmit();
    } else {
      flushPending();
    }
  }

  function recordAnswer(qid, value) {
    draft.answers[qid] = value;
    draft.pending[qid] = value;
    persistDraft();
    updateProgress();
    setStatus(hadFailure ? "Offline - retrying" : "Saved");
    flushPending();
  }

  /* ---------- submit (manual or automatic) ---------- */
  function doSubmit() {
    if (submitting) {
      return;
    }
    submitting = true;
    setStatus("Submitting...");
    window.fetch(config.submit_url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers: draft.answers, auto_submitted: autoFlag })
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (body) {
        return { response: response, body: body };
      });
    }).then(function (result) {
      submitting = false;
      if (result.response.status >= 500) {
        throw new Error("server error");
      }
      if (result.response.ok || (result.response.status === 409 && result.body.redirect)) {
        clearDraft();
        window.location.href = result.body.redirect;
        return;
      }
      showMessage(result.body.error || "The quiz could not be submitted.");
      setStatus("Not submitted");
      if (!autoFlag) {
        submitRequested = false; // let the student try again
        form.querySelectorAll("input, button").forEach(function (control) { control.disabled = false; });
        showQuestion(current);
      }
    }).catch(function () {
      submitting = false;
      hadFailure = true;
      setStatus("Offline - retrying");
    });
  }

  function requestSubmit(isAuto) {
    if (submitRequested) {
      return;
    }
    submitRequested = true;
    autoFlag = isAuto;
    els.auto.value = isAuto ? "1" : "0";
    lockInputs();
    if (isAuto) {
      showMessage("Time is up. Submitting your answers...");
    }
    doSubmit();
  }

  /* ---------- countdown (starts from the server's remaining seconds) ---------- */
  function startCountdown() {
    if (config.remaining_seconds === null || config.remaining_seconds === undefined || !els.timer) {
      return;
    }
    const endsAt = window.performance.now() + config.remaining_seconds * 1000;
    const intervalId = window.setInterval(function () {
      const left = Math.max(0, Math.ceil((endsAt - window.performance.now()) / 1000));
      const minutes = String(Math.floor(left / 60)).padStart(2, "0");
      const seconds = String(left % 60).padStart(2, "0");
      els.timer.textContent = minutes + ":" + seconds;
      els.timer.classList.toggle("is-low", left <= 60);
      if (left === 0) {
        window.clearInterval(intervalId);
        requestSubmit(true);
      }
    }, 250);
  }

  /* ---------- wiring ---------- */
  form.addEventListener("change", function (event) {
    if (locked || !event.target.matches('input[type="radio"]')) {
      return;
    }
    recordAnswer(event.target.name.slice(2), event.target.value);
  });
  form.addEventListener("submit", function (event) {
    event.preventDefault(); // the page script submits with fetch so it can retry offline
  });
  navButtons.forEach(function (button) {
    button.addEventListener("click", function () { showQuestion(Number(button.dataset.goto)); });
  });
  els.prev.addEventListener("click", function () { showQuestion(current - 1); });
  els.next.addEventListener("click", function () { showQuestion(current + 1); });
  els.finish.addEventListener("click", openReview);
  els.back.addEventListener("click", closeReview);
  els.confirm.addEventListener("click", function () { requestSubmit(false); });
  window.addEventListener("online", syncNow);
  window.setInterval(function () {
    if (submitRequested || Object.keys(draft.pending).length > 0) {
      syncNow();
    }
  }, RETRY_MS);

  restore();
  showQuestion(0);
  flushPending();
  startCountdown();
})();
