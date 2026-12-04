import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import { LandingPage } from '@/pages/public/LandingPage';

describe('Loop public landing page', () => {
  it('explains the follow-up workflow and offers workspace registration', () => {
    render(<BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><LandingPage /></BrowserRouter>);

    expect(screen.getByRole('heading', { name: /never miss a patient follow-up/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /register your clinic/i })).toHaveAttribute('href', '/register');
    expect(screen.getByText(/multi-dose medication reminders/i)).toBeInTheDocument();
  });
});
