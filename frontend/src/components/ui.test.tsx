import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Button, ErrorAlert } from '@/components/ui';

describe('shared UI components', () => {
  it('prevents submitting while a button is loading', () => {
    render(<Button loading>Saving</Button>);
    expect(screen.getByRole('button', { name: /saving/i })).toBeDisabled();
  });

  it('exposes errors as an alert', () => {
    render(<ErrorAlert message="Could not load patient list" />);
    expect(screen.getByRole('alert')).toHaveTextContent('Could not load patient list');
  });
});
