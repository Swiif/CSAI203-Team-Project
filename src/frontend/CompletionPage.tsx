interface CompletionPageProps {
  /** Optional: lets the router send the student back to the dashboard. */
  onBackToDashboard?: () => void;
}

/** Shown after a successful submission (FR15 / UC15 step 4). */
export default function CompletionPage({ onBackToDashboard }: CompletionPageProps) {
  return (
    <main
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        padding: '24px',
        fontFamily: "'Segoe UI', system-ui, -apple-system, sans-serif",
        background: '#f5f7f9',
        color: '#1b2330',
      }}
    >
      <section style={{ maxWidth: 440, textAlign: 'center' }} aria-live="polite">
        <div
          aria-hidden="true"
          style={{
            width: 64,
            height: 64,
            margin: '0 auto 20px',
            borderRadius: '50%',
            background: '#0f5c6e',
            color: '#fff',
            fontSize: 32,
            lineHeight: '64px',
          }}
        >
          ✓
        </div>
        <h1 style={{ fontSize: 28, margin: '0 0 8px' }}>Quiz submitted</h1>
        <p style={{ margin: '0 0 24px', color: '#4a5565', lineHeight: 1.5 }}>
          Your answers have been received and graded. You can close this page.
        </p>
        {onBackToDashboard && (
          <button
            type="button"
            onClick={onBackToDashboard}
            style={{
              padding: '10px 20px',
              fontSize: 16,
              border: 0,
              borderRadius: 8,
              background: '#0f5c6e',
              color: '#fff',
              cursor: 'pointer',
            }}
          >
            Back to dashboard
          </button>
        )}
      </section>
    </main>
  );
}
