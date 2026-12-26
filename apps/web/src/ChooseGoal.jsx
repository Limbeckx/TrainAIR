import { useState } from 'react';

export const GOALS = [
  { id: 'event', label: 'Event', detail: 'Prepare for an event' },
  { id: 'raise_ftp', label: 'Raise FTP', detail: 'Build sustainable power' },
  { id: 'get_fit', label: 'Get fit', detail: 'Build a steady routine' },
  { id: 'ride_farther', label: 'Ride farther', detail: 'Work toward a longer ride' },
];

export function ChooseGoal({ onSubmit = () => {} }) {
  const [goal, setGoal] = useState('raise_ftp');
  const [weeks, setWeeks] = useState(8);
  const isEvent = goal === 'event';

  function handleSubmit(event) {
    event.preventDefault();
    onSubmit(isEvent
      ? { goal_type: goal }
      : { goal_type: goal, duration_weeks: weeks });
  }

  return (
    <main className="app-shell">
      <header className="app-header">
        <div>
          <strong className="brand">TrainAIR</strong>
          <span className="muted">Frontend prototype</span>
        </div>
        <div className="rider-chip" aria-label="Synthetic rider">
          <span aria-hidden="true">SE</span>
          <span>Sam Example</span>
        </div>
      </header>

      <section className="goal-layout" aria-labelledby="goal-heading">
        <div className="goal-copy">
          <p className="eyebrow">Step 2 of 4 · Synthetic rider</p>
          <h1 id="goal-heading">Choose your goal</h1>
          <p className="lede">Pick a target. Non-event goals also need a plan length.</p>
          <p className="synthetic-email">sam.example@example.test</p>

          <form onSubmit={handleSubmit}>
            <fieldset className="choice-group">
              <legend>Choose your training goal</legend>
              <div className="goal-list">
                {GOALS.map((item) => (
                  <label
                    key={item.id}
                    className={`goal-option ${goal === item.id ? 'selected' : ''}`}
                  >
                    <input
                      type="radio"
                      name="goal"
                      value={item.id}
                      aria-label={`goal: ${item.label}`}
                      checked={goal === item.id}
                      onChange={() => setGoal(item.id)}
                    />
                    <span>
                      <strong>{item.label}</strong>
                      <small>{item.detail}</small>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>

            {!isEvent && (
              <fieldset className="choice-group duration-group" aria-label="Plan duration">
                <legend>Choose a duration</legend>
                <p className="helper">For non-event goals only</p>
                <div className="duration-list">
                  {[8, 12].map((option) => (
                    <label key={option} className="duration-option">
                      <input
                        type="radio"
                        name="duration"
                        value={option}
                        checked={weeks === option}
                        onChange={() => setWeeks(option)}
                      />
                      {option} weeks
                    </label>
                  ))}
                </div>
              </fieldset>
            )}

            <div className="form-footer">
              <p className="helper">
                Plan output is deterministic. This prototype does not generate or save a plan.
              </p>
              <button type="submit">Continue</button>
            </div>
          </form>
        </div>

        <aside className="preview-card" aria-label="Prototype scope">
          <span className="badge">V1 · Deterministic plans</span>
          <h2>A steady system for strong rides</h2>
          <p>
            This screen uses synthetic data only. Goal selection and duration are local UI state;
            no rider record, training plan, or backend request is created.
          </p>
          <ul>
            <li>Four contract-aligned goals</li>
            <li>8 or 12 weeks for non-event goals</li>
            <li>Keyboard labels and visible focus states</li>
          </ul>
        </aside>
      </section>
    </main>
  );
}
