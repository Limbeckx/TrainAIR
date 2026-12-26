import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ChooseGoal } from './ChooseGoal';

describe('ChooseGoal', () => {
  it('offers exactly the four contract goal types', () => {
    render(<ChooseGoal />);

    const goals = screen.getAllByRole('radio', { name: /goal:/i });
    expect(goals.map((goal) => goal.value)).toEqual([
      'event',
      'raise_ftp',
      'get_fit',
      'ride_farther',
    ]);
    expect(screen.queryByText(/get faster/i)).not.toBeInTheDocument();
  });

  it('requires 8 or 12 weeks for non-event goals', async () => {
    const user = userEvent.setup();
    render(<ChooseGoal />);

    await user.click(screen.getByRole('radio', { name: /goal: Raise FTP/i }));
    const durations = screen.getAllByRole('radio', { name: /weeks$/i });
    expect(durations.map((duration) => duration.value)).toEqual(['8', '12']);
    expect(durations[0]).toBeChecked();
  });

  it('hides duration and excludes duration from submission for an event goal', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<ChooseGoal onSubmit={onSubmit} />);

    await user.click(screen.getByRole('radio', { name: /goal: Event/i }));
    expect(screen.queryByRole('group', { name: /plan duration/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(onSubmit).toHaveBeenCalledWith({ goal_type: 'event' });
  });

  it('submits a contract-aligned non-event goal and duration', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<ChooseGoal onSubmit={onSubmit} />);

    await user.click(screen.getByRole('radio', { name: /goal: Ride farther/i }));
    await user.click(screen.getByRole('radio', { name: '12 weeks' }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(onSubmit).toHaveBeenCalledWith({
      goal_type: 'ride_farther',
      duration_weeks: 12,
    });
  });

  it('uses synthetic sample data only', () => {
    render(<ChooseGoal />);

    expect(screen.getByText('Sam Example')).toBeInTheDocument();
    expect(screen.getByText('sam.example@example.test')).toBeInTheDocument();
  });
});
