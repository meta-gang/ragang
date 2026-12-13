import styled from 'styled-components';

export const CardContainer = styled.div<{ $tone?: 'success' | 'danger' | 'accent' | 'neutral' }>`
  background: var(--surface);
  padding: 16px 18px;
  border-radius: 14px;
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  border-top: 3px solid
    ${(p) =>
      p.$tone === 'danger'
        ? 'var(--danger)'
        : p.$tone === 'success'
          ? 'var(--success)'
          : p.$tone === 'accent'
            ? 'var(--accent)'
            : 'var(--border)'};
  @media (max-width: 640px) {
    padding: 16px;
  }
`;
export const CardTitle = styled.h3`
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  font-weight: 600;
  color: var(--muted);
`;
export const CardValue = styled.p`
  margin: 0;
  font-size: clamp(26px, 2.4vw, 30px);
  line-height: 1.15;
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
`;
export const CardDescription = styled.p`
  margin: 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
`;
export const CardChange = styled.p<{ $isPositive: boolean }>`
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: ${(p) => (p.$isPositive ? 'var(--success)' : 'var(--danger)')};
`;
