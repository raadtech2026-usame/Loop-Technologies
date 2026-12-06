import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import { LandingPage } from '@/pages/public/LandingPage';

describe('Loop public landing page', () => {
  it('explains the cross-industry workspace and offers registration', () => {
    render(<BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><LandingPage /></BrowserRouter>);

    expect(screen.getByRole('heading', { name: /keep your work moving every day/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /create organization workspace/i })).toHaveAttribute('href', '/register');
    expect(screen.getByRole('heading', { name: /flexible workflows/i })).toBeInTheDocument();
  });
});
